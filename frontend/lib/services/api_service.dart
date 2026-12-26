import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:mime/mime.dart';

import '../config.dart';

/// A problem that can be shown to the user as it is.
class ApiException implements Exception {
  final String message;
  const ApiException(this.message);

  @override
  String toString() => message;
}

/// The backend's reply to a message: text, or links to matching images.
class BotReply {
  final String? text;
  final List<String> images;
  const BotReply({this.text, this.images = const []});
}

/// All calls to the IntelliDocs backend. Every method throws [ApiException] on failure.
class ApiService {
  const ApiService();

  /// Uploads a file and returns a message to show in the chat.
  Future<String> uploadFile(File file) async {
    final request =
        http.MultipartRequest('POST', Uri.parse('$apiBaseUrl/api/upload'));
    final mimeType = lookupMimeType(file.path);
    request.files.add(await http.MultipartFile.fromPath(
      'file',
      file.path,
      contentType: mimeType == null ? null : MediaType.parse(mimeType),
    ));
    final body = await _send(request);
    final warnings = (body['warnings'] as List? ?? []).cast<String>();
    return [body['message'] ?? 'File uploaded', ...warnings].join('\n');
  }

  /// Sends a message. [mode]: 0 = automatic, 1 = documents, 2 = images, 3 = chat.
  Future<BotReply> ask(String prompt, int mode) async {
    final request = http.MultipartRequest(
        'POST', Uri.parse('$apiBaseUrl/api/process-input/$mode'))
      ..fields['text_prompt'] = prompt;
    final body = await _send(request);
    final response = body['response'];
    if (response is List) return BotReply(images: response.cast<String>());
    if (response is! String) {
      throw const ApiException('The server sent an unexpected reply.');
    }
    final sources = (body['sources'] as List? ?? [])
        .map((s) => '[${s['number']}] ${s['filename']}, page ${s['page']}');
    return BotReply(
      text: sources.isEmpty
          ? response
          : '$response\n\nSources:\n${sources.join('\n')}',
    );
  }

  Future<List<Map<String, dynamic>>> listFiles() async {
    final body =
        await _send(http.Request('GET', Uri.parse('$apiBaseUrl/api/files')));
    return (body['files'] as List).cast<Map<String, dynamic>>();
  }

  Future<Map<String, dynamic>> _send(http.BaseRequest request) async {
    final http.Response response;
    try {
      response = await http.Response.fromStream(await request.send());
    } on Exception {
      throw const ApiException(
          'Cannot reach the server at $apiBaseUrl. Is the backend running?');
    }
    Object? body;
    try {
      body = jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      body = null;
    }
    if (response.statusCode != 200) {
      final detail = body is Map ? body['detail'] : null;
      throw ApiException(detail is String
          ? detail
          : 'The server failed (error ${response.statusCode}).');
    }
    if (body is! Map<String, dynamic>) {
      throw const ApiException('The server sent an unexpected reply.');
    }
    return body;
  }
}
