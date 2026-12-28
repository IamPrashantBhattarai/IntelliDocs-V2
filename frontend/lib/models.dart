import 'package:flutter/cupertino.dart';

/// How a question is answered. `key` is the number the backend expects in
/// POST /api/process-input/{key}.
enum AnswerMode {
  auto(0, 'Auto', 'Picks the best way for each question.', CupertinoIcons.arrow_branch),
  answers(1, 'Answers', 'Reads your documents and shows the file and page.', CupertinoIcons.doc_text),
  photos(2, 'Photos', 'Finds the photos that match what you describe.', CupertinoIcons.photo),
  chat(3, 'Chat', 'General questions. Does not look at your files.', CupertinoIcons.chat_bubble);

  final int key;
  final String label;
  final String description;
  final IconData icon;
  const AnswerMode(this.key, this.label, this.description, this.icon);
}

const _imageFormats = {'jpg', 'jpeg', 'png', 'webp'};

/// One uploaded file.
class Document {
  final String id;
  final String filename;
  final String url;
  final String format; // pdf, txt, jpg, png or webp
  final int pages;
  final DateTime? addedOn;
  final List<String> warnings;

  Document.fromJson(Map<String, dynamic> json)
      : id = json['public_id'],
        filename = json['filename'],
        url = json['url'],
        format = json['format'],
        pages = json['pages'] ?? 1,
        addedOn = DateTime.tryParse(json['created_at'] ?? '')?.toLocal(),
        warnings = List<String>.from(json['warnings'] ?? []);

  bool get isImage => _imageFormats.contains(format);

  /// True when OCR found nothing, so questions about this file cannot be answered.
  bool get hasNoText => warnings.any((w) => w.startsWith('No readable text'));
}

/// The place in a document that an answer came from.
class Source {
  final int number; // the [1] in the answer
  final String documentId;
  final String filename;
  final String url;
  final String format;
  final int page;
  final String snippet;

  Source.fromJson(Map<String, dynamic> json)
      : number = json['number'],
        documentId = json['public_id'],
        filename = json['filename'],
        url = json['url'],
        format = json['format'] ?? '',
        page = json['page'],
        snippet = json['snippet'] ?? '';

  bool get isImage => _imageFormats.contains(format);
}

/// One photo found by a photo search.
class PhotoResult {
  final String documentId;
  final String filename;
  final String url;

  PhotoResult.fromJson(Map<String, dynamic> json)
      : documentId = json['public_id'],
        filename = json['filename'],
        url = json['url'];
}

/// The backend's reply to a question: text with sources, or photos.
class BotReply {
  final AnswerMode usedMode; // what the backend really did, also when asked with Auto
  final String text;
  final List<Source> sources;
  final List<PhotoResult> photos;
  final bool passagesOnly; // no Groq key: only the closest passages, no written answer
  final List<String> numbersToCheck; // may have been read wrongly from the photo

  BotReply({
    required this.usedMode,
    this.text = '',
    this.sources = const [],
    this.photos = const [],
    this.passagesOnly = false,
    this.numbersToCheck = const [],
  });
}

class UploadResult {
  final Document document;
  final bool alreadyUploaded;
  UploadResult(this.document, this.alreadyUploaded);
}
