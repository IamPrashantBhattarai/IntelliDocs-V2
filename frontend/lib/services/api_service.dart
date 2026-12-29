import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:mime/mime.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../config.dart';
import '../models.dart';
import 'log.dart';
import 'pairing.dart';

enum ApiProblem {
  offline, // the backend did not reply
  missingKey, // the backend has no Groq key, so Chat cannot work
  refused, // the backend replied with an error message
}

/// A problem that can be shown to the user as it is.
class ApiException implements Exception {
  final ApiProblem problem;
  final String message;
  const ApiException(this.problem, this.message);

  @override
  String toString() => message;
}

/// All calls to the IntelliDocs backend. Every method throws [ApiException] on failure.
class ApiService {
  const ApiService();

  /// Exchanges the 6-digit code shown by the backend for this phone's own key.
  Future<void> pair(String code) async {
    final request = http.MultipartRequest('POST', _address('/api/pair'));
    request.fields['code'] = code;
    final body = await _send(request);
    await Pairing.save(body['key']);
  }

  Future<UploadResult> uploadFile(File file) async {
    final request = http.MultipartRequest('POST', _address('/api/upload'));
    final mimeType = lookupMimeType(file.path);
    request.files.add(await http.MultipartFile.fromPath(
      'file',
      file.path,
      contentType: mimeType == null ? null : MediaType.parse(mimeType),
    ));
    final body = await _send(request);
    return UploadResult(Document.fromJson(body), body['already_uploaded'] ?? false);
  }

  Future<BotReply> ask(String question, AnswerMode mode) async {
    final request = http.MultipartRequest('POST', _address('/api/process-input/${mode.key}'));
    request.fields['text_prompt'] = question;
    final body = await _send(request);

    final usedMode = switch (body['model']) {
      'text_retrieval' => AnswerMode.answers,
      'image_retrieval' => AnswerMode.photos,
      _ => AnswerMode.chat,
    };
    final response = body['response'];
    return BotReply(
      usedMode: usedMode,
      // For photos "response" is a list of links, and "results" has the details.
      text: response is String ? response : '',
      sources: _list(body['sources']).map(Source.fromJson).toList(),
      photos: _list(body['results']).map(PhotoResult.fromJson).toList(),
      passagesOnly: body['passages_only'] ?? false,
      numbersToCheck: List<String>.from(body['numbers_to_check'] ?? []),
    );
  }

  Future<List<Document>> listFiles() async {
    final body = await _send(http.Request('GET', _address('/api/files')));
    return _list(body['files']).map(Document.fromJson).toList();
  }

  Future<void> deleteFile(String id) async {
    await _send(http.Request('DELETE', _address('/api/files/$id')));
  }

  /// Saves a copy on the phone, because other apps can only open local files.
  Future<File> downloadFile(Document document) async {
    final http.Response response;
    try {
      response = await http.get(Uri.parse(document.url), headers: Pairing.headersFor(document.url));
    } on Exception catch (e) {
      log('Api', 'download failed: ${e.runtimeType}');
      throw _offline;
    }
    if (response.statusCode != 200) {
      throw ApiException(ApiProblem.refused, 'The file could not be downloaded (error ${response.statusCode}).');
    }
    // The phone chooses the app by the ending, so make sure the name has the right one.
    var name = p.basename(document.filename);
    if (p.extension(name).toLowerCase() != '.${document.format}') name = '$name.${document.format}';
    final folder = Directory(p.join((await getTemporaryDirectory()).path, document.id));
    await folder.create(recursive: true);
    return File(p.join(folder.path, name)).writeAsBytes(response.bodyBytes);
  }

  // ---- helpers ------------------------------------------------------------------

  static const _offline = ApiException(
      ApiProblem.offline, 'Check that the backend is running and that this phone is on the same network.');

  Uri _address(String path) => Uri.parse('$apiBaseUrl$path');

  List<Map<String, dynamic>> _list(Object? json) => (json as List? ?? []).cast<Map<String, dynamic>>();

  /// Sends a request and returns the JSON reply. All errors are turned into [ApiException] here.
  Future<Map<String, dynamic>> _send(http.BaseRequest request) async {
    final name = '${request.method} ${request.url.path}';
    request.headers.addAll(Pairing.headersFor(request.url.toString()));
    final http.Response response;
    try {
      response = await http.Response.fromStream(await request.send());
    } on Exception catch (e) {
      log('Api', '$name -> no reply (${e.runtimeType})');
      throw _offline;
    }
    log('Api', '$name -> ${response.statusCode}');

    Object? body;
    try {
      body = jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      body = null; // not JSON, handled below
    }
    if (response.statusCode == 401) Pairing.isNeeded.value = true; // shows the PairScreen
    if (response.statusCode != 200) {
      final detail = body is Map ? body['detail'] : null;
      final message = detail is String ? detail : 'The server failed (error ${response.statusCode}).';
      final missingKey = response.statusCode == 503 && message.contains('GROQ_API_KEY');
      throw ApiException(missingKey ? ApiProblem.missingKey : ApiProblem.refused, message);
    }
    if (body is! Map<String, dynamic>) {
      throw const ApiException(ApiProblem.refused, 'The server sent an unexpected reply.');
    }
    return body;
  }
}
