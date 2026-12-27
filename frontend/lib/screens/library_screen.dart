import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../config.dart';
import '../models.dart';
import '../services/api_service.dart';
import '../services/log.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'document_screen.dart';

enum LibraryFilter { all, files, photos }

/// All uploaded documents.
class LibraryScreen extends StatefulWidget {
  final VoidCallback onAddDocument;
  final void Function(List<Document>) onLoaded;
  const LibraryScreen({super.key, required this.onAddDocument, required this.onLoaded});

  @override
  State<LibraryScreen> createState() => LibraryScreenState();
}

/// Public, because HomeScreen calls [loadFiles].
class LibraryScreenState extends State<LibraryScreen> {
  final _api = const ApiService();
  List<Document>? _documents; // null until the first successful load
  ApiException? _error;
  LibraryFilter _filter = LibraryFilter.all;

  @override
  void initState() {
    super.initState();
    loadFiles();
  }

  Future<void> loadFiles() async {
    try {
      final documents = await _api.listFiles();
      log('Library', '${documents.length} documents loaded');
      if (!mounted) return;
      setState(() {
        _documents = documents;
        _error = null;
      });
      widget.onLoaded(documents);
    } on ApiException catch (e) {
      log('Library', 'loading failed: ${e.problem.name}');
      if (mounted) setState(() => _error = e);
    }
  }

  Future<void> _open(Document document) async {
    final deleted = await openDocumentScreen(context, document, openedFrom: 'Library');
    if (deleted) await loadFiles();
  }

  // ---- layout -----------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      bottom: false,
      child: RefreshIndicator.adaptive(
        onRefresh: loadFiles, // pull down to load again
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(AppSizes.side, 16, AppSizes.side, 24),
          children: [
            Semantics(header: true, child: const Text('Library', style: AppText.largeTitle)),
            const SizedBox(height: 12),
            ..._buildContent(),
          ],
        ),
      ),
    );
  }

  List<Widget> _buildContent() {
    final documents = _documents;
    if (_error != null) return [_buildError(_error!)];
    if (documents == null) {
      return const [Padding(padding: EdgeInsets.only(top: 120), child: CupertinoActivityIndicator())];
    }
    if (documents.isEmpty) return [_buildEmpty()];

    final files = documents.where((d) => !d.isImage).toList();
    final photos = documents.where((d) => d.isImage).toList();
    return [
      _buildFilter(),
      if (_filter != LibraryFilter.photos && (files.isNotEmpty || _filter == LibraryFilter.files)) ...[
        _buildSectionTitle('Files'),
        files.isEmpty
            ? const Text('No files yet.', style: AppText.bodySoft)
            : GroupedList(rows: [for (final file in files) _buildFileRow(file)]),
      ],
      if (_filter != LibraryFilter.files && (photos.isNotEmpty || _filter == LibraryFilter.photos)) ...[
        _buildSectionTitle('Photos'),
        if (photos.isEmpty) const Text('No photos yet.', style: AppText.bodySoft),
        // Two photos in each row
        for (var i = 0; i < photos.length; i += 2)
          Padding(
            padding: const EdgeInsets.only(bottom: 18),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(child: _buildPhoto(photos[i])),
                const SizedBox(width: 14),
                Expanded(child: i + 1 < photos.length ? _buildPhoto(photos[i + 1]) : const SizedBox()),
              ],
            ),
          ),
      ],
    ];
  }

  Widget _buildFilter() {
    return CupertinoSlidingSegmentedControl<LibraryFilter>(
      groupValue: _filter,
      backgroundColor: AppColors.fill,
      thumbColor: AppColors.surface,
      padding: const EdgeInsets.all(3),
      onValueChanged: (filter) => setState(() => _filter = filter ?? LibraryFilter.all),
      children: {
        LibraryFilter.all: _buildFilterLabel('All', LibraryFilter.all),
        LibraryFilter.files: _buildFilterLabel('Files', LibraryFilter.files),
        LibraryFilter.photos: _buildFilterLabel('Photos', LibraryFilter.photos),
      },
    );
  }

  Widget _buildFilterLabel(String label, LibraryFilter filter) {
    final color = _filter == filter ? AppColors.ink : AppColors.inkSoft;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 11),
      child: Text(label, style: AppText.support.copyWith(color: color, fontWeight: FontWeight.w600)),
    );
  }

  Widget _buildSectionTitle(String title) {
    return Padding(
      padding: const EdgeInsets.only(top: 22, bottom: 10),
      child: Semantics(header: true, child: Text(title, style: AppText.section)),
    );
  }

  Widget _buildFileRow(Document file) {
    return CupertinoButton(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      onPressed: () => _open(file),
      child: Row(
        children: [
          const IconTile(CupertinoIcons.doc_text),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(file.filename, maxLines: 1, overflow: TextOverflow.ellipsis, style: AppText.body),
                _buildInfo(file, '${formatPages(file.pages)} · ${formatDate(file.addedOn)}'),
              ],
            ),
          ),
          const SizedBox(width: 8),
          chevron,
        ],
      ),
    );
  }

  Widget _buildPhoto(Document photo) {
    return CupertinoButton(
      padding: EdgeInsets.zero,
      onPressed: () => _open(photo),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          RemotePhoto(photo.url, width: double.infinity, height: 106),
          const SizedBox(height: 8),
          Text(photo.filename,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppText.support.copyWith(color: AppColors.ink, fontWeight: FontWeight.w500)),
          _buildInfo(photo, formatDate(photo.addedOn)),
        ],
      ),
    );
  }

  /// The line under a name. Files without text get a warning instead.
  Widget _buildInfo(Document document, String info) {
    if (!document.hasNoText) return Text(info, style: AppText.caption);
    return Row(
      children: [
        const Icon(CupertinoIcons.exclamationmark_triangle, size: 13, color: AppColors.amber),
        const SizedBox(width: 5),
        Flexible(child: Text('No text found', style: AppText.caption.copyWith(color: AppColors.amber))),
      ],
    );
  }

  Widget _buildEmpty() {
    return _buildMessage(
      picture: const IconTile(CupertinoIcons.rectangle_stack, size: 88),
      title: 'No documents yet',
      text: 'Photos and files you add will be kept here, ready to open or ask about.',
      button: AppButton(label: 'Add a document', icon: CupertinoIcons.plus, onPressed: widget.onAddDocument),
    );
  }

  Widget _buildError(ApiException error) {
    final isOffline = error.problem == ApiProblem.offline;
    return _buildMessage(
      picture: IconTile(
        isOffline ? CupertinoIcons.wifi_exclamationmark : CupertinoIcons.exclamationmark_triangle,
        size: 72,
        color: AppColors.red,
        background: AppColors.redTint,
      ),
      title: isOffline ? 'Can’t reach your server' : 'The library could not be loaded',
      text: isOffline ? 'There was no reply from $apiBaseUrl. ${error.message}' : error.message,
      button: AppButton(label: 'Try again', onPressed: loadFiles),
    );
  }

  Widget _buildMessage(
      {required Widget picture, required String title, required String text, required Widget button}) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(8, 110, 8, 0),
      child: Column(
        children: [
          picture,
          const SizedBox(height: 24),
          Text(title, textAlign: TextAlign.center, style: AppText.sheetTitle),
          const SizedBox(height: 8),
          Text(text, textAlign: TextAlign.center, style: AppText.bodySoft),
          const SizedBox(height: 22),
          button,
        ],
      ),
    );
  }
}
