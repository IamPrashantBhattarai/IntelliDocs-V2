import 'dart:io';

import 'package:path/path.dart' as p;

import 'models.dart';
import 'services/api_service.dart';

/// One entry in the conversation: a question with its answer, or an uploaded file.
sealed class ChatEntry {}

/// While `reply` and `error` are both null, the answer is still loading.
class Exchange extends ChatEntry {
  final String question;
  final AnswerMode mode;
  BotReply? reply;
  ApiException? error;
  Exchange(this.question, this.mode);
}

/// While `result` and `error` are both null, the file is still uploading.
class Upload extends ChatEntry {
  final File file;
  UploadResult? result;
  ApiException? error;
  Upload(this.file);

  String get filename => result?.document.filename ?? p.basename(file.path);
}
