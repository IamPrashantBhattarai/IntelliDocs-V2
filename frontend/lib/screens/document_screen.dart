import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:open_filex/open_filex.dart';

import '../models.dart';
import '../services/api_service.dart';
import '../services/log.dart';
import '../services/pairing.dart';
import '../sheets/document_sheets.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Opens [DocumentScreen]. Returns true if the document was deleted there.
Future<bool> openDocumentScreen(BuildContext context, Document document, {required String openedFrom}) async {
  final deleted = await Navigator.push<bool>(
    context,
    CupertinoPageRoute(builder: (context) => DocumentScreen(document: document, openedFrom: openedFrom)),
  );
  return deleted ?? false;
}

/// Shows one document. Photos can be zoomed; PDF and text files open in the phone's own app.
class DocumentScreen extends StatefulWidget {
  final Document document;
  final String openedFrom; // text of the back button
  const DocumentScreen({super.key, required this.document, required this.openedFrom});

  @override
  State<DocumentScreen> createState() => _DocumentScreenState();
}

class _DocumentScreenState extends State<DocumentScreen> {
  final _api = const ApiService();
  bool _isBusy = false; // true while opening or deleting, so buttons cannot be pressed twice

  Document get _document => widget.document;

  Future<void> _openInOtherApp() async {
    setState(() => _isBusy = true);
    String? problem;
    try {
      final file = await _api.downloadFile(_document);
      final result = await OpenFilex.open(file.path);
      log('Document', 'open in other app: ${result.type.name}');
      if (result.type != ResultType.done) problem = 'No app on this phone can open this file.';
    } on ApiException catch (e) {
      problem = e.message;
    }
    if (!mounted) return;
    setState(() => _isBusy = false);
    if (problem != null) showNotice(context, problem);
  }

  Future<void> _delete() async {
    if (!await confirmDelete(context, _document)) return;
    if (!mounted) return;
    setState(() => _isBusy = true);
    try {
      await _api.deleteFile(_document.id);
      log('Document', 'deleted');
      HapticFeedback.mediumImpact();
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (e) {
      log('Document', 'delete failed: ${e.problem.name}');
      if (!mounted) return;
      setState(() => _isBusy = false);
      showNotice(context, e.message);
    }
  }

  // ---- layout -----------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: CupertinoNavigationBar(
        backgroundColor: AppColors.ground,
        border: null,
        leading: _buildBackButton(),
        middle: Text(_document.filename, overflow: TextOverflow.ellipsis, style: AppText.headline),
      ),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(child: _document.isImage ? _buildPhoto() : _buildFile()),
            _buildActions(),
          ],
        ),
      ),
    );
  }

  Widget _buildBackButton() {
    return CupertinoNavigationBarBackButton(
      color: AppColors.leaf,
      previousPageTitle: widget.openedFrom,
      onPressed: () => Navigator.pop(context, false),
    );
  }

  Widget _buildPhoto() {
    return InteractiveViewer(
      maxScale: 6,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: Image.network(
              _document.url,
              headers: Pairing.headersFor(_document.url),
              semanticLabel: _document.filename,
              loadingBuilder: (context, child, progress) =>
                  progress == null ? child : const CupertinoActivityIndicator(),
              errorBuilder: (context, error, stackTrace) =>
                  const Text('This photo could not be loaded.', style: AppText.bodySoft),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildFile() {
    final type = _document.format.toUpperCase();
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 36),
        child: Column(
          children: [
            Container(
              width: 160,
              height: 204,
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(AppSizes.radiusTile),
                boxShadow: cardShadow,
              ),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(CupertinoIcons.doc_text, size: 56, color: AppColors.leaf),
                  const SizedBox(height: 12),
                  Text(type, style: AppText.headline.copyWith(color: AppColors.leafDark)),
                ],
              ),
            ),
            const SizedBox(height: 28),
            Text(_document.filename, textAlign: TextAlign.center, style: AppText.sheetTitle),
            const SizedBox(height: 4),
            Text('${formatPages(_document.pages)} · Added ${formatDate(_document.addedOn)}',
                textAlign: TextAlign.center, style: AppText.support),
            const SizedBox(height: 22),
            SizedBox(
              width: double.infinity,
              child: AppButton(
                  label: _isBusy ? 'Opening...' : 'Open $type', onPressed: _isBusy ? null : _openInOtherApp),
            ),
            const SizedBox(height: 10),
            const Text('Opens in another app on this phone.', style: AppText.caption),
          ],
        ),
      ),
    );
  }

  Widget _buildActions() {
    return Padding(
      padding: const EdgeInsets.fromLTRB(AppSizes.side, 8, AppSizes.side, 12),
      child: Row(
        children: [
          Expanded(
            child: _buildAction('Details', CupertinoIcons.info_circle, AppColors.ink,
                () => showDetailsSheet(context, _document)),
          ),
          const SizedBox(width: 12),
          Expanded(child: _buildAction('Delete', CupertinoIcons.trash, AppColors.red, _isBusy ? null : _delete)),
        ],
      ),
    );
  }

  Widget _buildAction(String label, IconData icon, Color color, VoidCallback? onPressed) {
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppSizes.radiusButton),
        boxShadow: cardShadow,
      ),
      child: CupertinoButton(
        color: AppColors.surface,
        disabledColor: AppColors.fill,
        borderRadius: BorderRadius.circular(AppSizes.radiusButton),
        padding: const EdgeInsets.symmetric(vertical: 14),
        minimumSize: const Size(44, 50),
        onPressed: onPressed,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 20, color: color),
            const SizedBox(width: 8),
            Flexible(child: Text(label, maxLines: 1, style: AppText.headline.copyWith(color: color))),
          ],
        ),
      ),
    );
  }
}
