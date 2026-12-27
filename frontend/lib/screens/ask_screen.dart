import 'dart:io';

import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../conversation.dart';
import '../models.dart';
import '../services/api_service.dart';
import '../services/log.dart';
import '../sheets/mode_sheet.dart';
import '../sheets/source_sheet.dart';
import '../theme.dart';
import '../widgets/common.dart';
import '../widgets/exchange_view.dart';
import '../widgets/upload_view.dart';
import 'document_screen.dart';

class AskScreen extends StatefulWidget {
  final bool hasDocuments; // only changes the text on the first-use screen
  final VoidCallback onAddDocument;
  final VoidCallback onRetakePhoto;
  final VoidCallback onLibraryChanged;

  const AskScreen({
    super.key,
    required this.hasDocuments,
    required this.onAddDocument,
    required this.onRetakePhoto,
    required this.onLibraryChanged,
  });

  @override
  State<AskScreen> createState() => AskScreenState();
}

/// Public, because HomeScreen calls [uploadFile].
class AskScreenState extends State<AskScreen> {
  static const _examples = [
    'What is my citizenship number?',
    'मेरो जग्गाको क्षेत्रफल कति हो?',
    'Bluebook ko myaad kahile samma cha?',
  ];

  final _api = const ApiService();
  final _controller = TextEditingController();
  final _scroll = ScrollController();
  final List<ChatEntry> _entries = [];
  AnswerMode _mode = AnswerMode.auto;

  @override
  void dispose() {
    _controller.dispose();
    _scroll.dispose();
    super.dispose();
  }

  // ---- asking a question --------------------------------------------------------------

  void _send(String text) {
    final question = text.trim();
    if (question.isEmpty) return;
    final exchange = Exchange(question, _mode);
    setState(() {
      _entries.add(exchange);
      _controller.clear();
    });
    _loadAnswer(exchange);
  }

  /// Also used by "Try again".
  Future<void> _loadAnswer(Exchange exchange) async {
    log('Ask', 'question sent, mode ${exchange.mode.label}');
    setState(() => exchange.error = null);
    _scrollToEnd();
    try {
      exchange.reply = await _api.ask(exchange.question, exchange.mode);
      log('Ask', 'answered with ${exchange.reply!.usedMode.label}, ${exchange.reply!.sources.length} sources');
    } on ApiException catch (e) {
      log('Ask', 'question failed: ${e.problem.name}');
      exchange.error = e;
    }
    if (!mounted) return; // the screen was closed while waiting
    setState(() {});
    _scrollToEnd();
  }

  Future<void> _chooseMode() async {
    final mode = await showModeSheet(context, _mode);
    if (mode == null || !mounted) return;
    HapticFeedback.selectionClick();
    log('Ask', 'mode changed to ${mode.label}');
    setState(() => _mode = mode);
  }

  // ---- uploading a file ---------------------------------------------------------------

  Future<void> uploadFile(File file) async {
    final upload = Upload(file);
    setState(() => _entries.add(upload));
    await _runUpload(upload);
  }

  /// Also used by "Try again".
  Future<void> _runUpload(Upload upload) async {
    log('Ask', 'upload started');
    setState(() => upload.error = null);
    _scrollToEnd();
    try {
      upload.result = await _api.uploadFile(upload.file);
      log('Ask', 'upload finished, ${upload.result!.document.warnings.length} warnings');
    } on ApiException catch (e) {
      log('Ask', 'upload failed: ${e.problem.name}');
      upload.error = e;
    }
    if (!mounted) return;
    setState(() {});
    _scrollToEnd();
  }

  // ---- opening things -------------------------------------------------------------------

  Future<void> _openSource(Source source) async {
    final openDocument = await showSourceSheet(context, source);
    if (openDocument == true) await _openDocument(source.documentId);
  }

  Future<void> _openDocument(String id) async {
    try {
      final files = await _api.listFiles();
      if (!mounted) return;
      final document = files.where((f) => f.id == id).firstOrNull;
      if (document == null) {
        showNotice(context, 'This document is no longer in your library.');
        return;
      }
      final deleted = await openDocumentScreen(context, document, openedFrom: 'Ask');
      if (deleted) widget.onLibraryChanged();
    } on ApiException catch (e) {
      if (mounted) showNotice(context, e.message);
    }
  }

  void _scrollToEnd() {
    // Wait until the new entry is on the screen, then scroll to it.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      _scroll.animateTo(_scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
    });
  }

  // ---- layout -----------------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      bottom: false,
      child: Column(
        children: [
          _buildHeader(),
          Expanded(child: _entries.isEmpty ? _buildFirstUse() : _buildConversation()),
          _buildMessageBox(),
        ],
      ),
    );
  }

  Widget _buildHeader() {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Image.asset('assets/logo/logo_mark.png', width: 24, height: 24, excludeFromSemantics: true),
          const SizedBox(width: 8),
          const Flexible(child: Text('IntelliDocs', maxLines: 1, style: AppText.headline)),
        ],
      ),
    );
  }

  Widget _buildFirstUse() {
    return ListView(
      padding: const EdgeInsets.fromLTRB(AppSizes.side, 8, AppSizes.side, 20),
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      children: [
        const Text('Ask your documents', style: AppText.largeTitle),
        const SizedBox(height: 6),
        const Text('Add a photo of a certificate, card or bill, then ask about it in English or नेपाली.',
            style: AppText.bodySoft),
        const SizedBox(height: 20),
        AppCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const SizedBox(height: 4),
              const Center(child: IconTile(CupertinoIcons.doc_text_viewfinder, size: 88)),
              const SizedBox(height: 20),
              AppButton(
                label: widget.hasDocuments ? 'Add a document' : 'Add your first document',
                icon: CupertinoIcons.camera,
                onPressed: widget.onAddDocument,
              ),
            ],
          ),
        ),
        const SizedBox(height: 24),
        Padding(
          padding: const EdgeInsets.only(left: 4, bottom: 8),
          child: Text(widget.hasDocuments ? 'Try asking' : 'Then try asking',
              style: AppText.support.copyWith(fontWeight: FontWeight.w600)),
        ),
        GroupedList(rows: [for (final example in _examples) _buildExample(example)]),
      ],
    );
  }

  Widget _buildExample(String question) {
    return CupertinoButton(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      onPressed: () => _send(question),
      child: Row(
        children: [
          Expanded(child: Text(question, style: AppText.forContent(AppText.body, question))),
          const SizedBox(width: 8),
          chevron,
        ],
      ),
    );
  }

  Widget _buildConversation() {
    return ListView.separated(
      controller: _scroll,
      padding: const EdgeInsets.fromLTRB(AppSizes.side, 8, AppSizes.side, 20),
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      itemCount: _entries.length,
      separatorBuilder: (context, index) => const SizedBox(height: 28),
      itemBuilder: (context, index) {
        final entry = _entries[index];
        return switch (entry) {
          Exchange() => ExchangeView(
              exchange: entry,
              onTryAgain: () => _loadAnswer(entry),
              onOpenSource: _openSource,
              onOpenPhoto: (photo) => _openDocument(photo.documentId),
            ),
          Upload() => UploadView(
              upload: entry,
              onTryAgain: () => _runUpload(entry),
              onRetake: widget.onRetakePhoto,
              onChooseAnother: widget.onAddDocument,
              onOpen: (document) => _openDocument(document.id),
            ),
        };
      },
    );
  }

  Widget _buildMessageBox() {
    return Container(
      margin: const EdgeInsets.fromLTRB(16, 4, 16, 12),
      padding: const EdgeInsets.all(6),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(color: AppColors.line),
        boxShadow: cardShadow,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          _buildModeButton(),
          const SizedBox(width: 10),
          Expanded(child: _buildTextField()),
          const SizedBox(width: 6),
          _buildSendButton(),
        ],
      ),
    );
  }

  Widget _buildModeButton() {
    return CupertinoButton(
      color: AppColors.leafTint,
      borderRadius: BorderRadius.circular(22),
      padding: const EdgeInsets.symmetric(horizontal: 12),
      minimumSize: const Size(44, 44),
      onPressed: _chooseMode,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(_mode.icon, size: 18, color: AppColors.leafDark),
          const SizedBox(width: 6),
          Text(_mode.label,
              semanticsLabel: 'Answer mode: ${_mode.label}',
              textScaler: MediaQuery.textScalerOf(context).clamp(maxScaleFactor: 1.3),
              style: AppText.support.copyWith(color: AppColors.leafDark, fontWeight: FontWeight.w600)),
          const SizedBox(width: 4),
          const Icon(CupertinoIcons.chevron_down, size: 12, color: AppColors.leafDark),
        ],
      ),
    );
  }

  Widget _buildTextField() {
    return TextField(
      controller: _controller,
      minLines: 1,
      maxLines: 4,
      textInputAction: TextInputAction.send,
      onSubmitted: _send,
      style: AppText.body,
      decoration: const InputDecoration(
        hintText: 'Ask anything',
        hintStyle: AppText.bodySoft,
        border: InputBorder.none,
        isDense: true,
        contentPadding: EdgeInsets.symmetric(vertical: 10),
      ),
    );
  }

  Widget _buildSendButton() {
    // Rebuilt on every key press, so the button is grey while there is nothing to send.
    return ValueListenableBuilder(
      valueListenable: _controller,
      builder: (context, value, child) {
        final canSend = value.text.trim().isNotEmpty;
        return CupertinoButton(
          color: AppColors.leaf,
          disabledColor: AppColors.fill,
          borderRadius: BorderRadius.circular(22),
          padding: EdgeInsets.zero,
          minimumSize: const Size(44, 44),
          onPressed: canSend ? () => _send(_controller.text) : null,
          child: Icon(CupertinoIcons.arrow_up,
              size: 22, color: canSend ? Colors.white : AppColors.inkSoft, semanticLabel: 'Send'),
        );
      },
    );
  }
}
