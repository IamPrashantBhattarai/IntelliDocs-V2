import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:path/path.dart' as p;

import '../conversation.dart';
import '../models.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'common.dart';

/// An uploaded file in the conversation: uploading, ready, ready with a warning,
/// already in the library, or not added.
class UploadView extends StatelessWidget {
  final Upload upload;
  final VoidCallback onTryAgain;
  final VoidCallback onRetake;
  final VoidCallback onChooseAnother;
  final void Function(Document) onOpen;

  const UploadView({
    super.key,
    required this.upload,
    required this.onTryAgain,
    required this.onRetake,
    required this.onChooseAnother,
    required this.onOpen,
  });

  bool get _isImage =>
      ['.jpg', '.jpeg', '.png', '.webp'].contains(p.extension(upload.file.path).toLowerCase());

  @override
  Widget build(BuildContext context) {
    final error = upload.error;
    final result = upload.result;
    return AppCard(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (error != null)
            ..._buildError(error)
          else if (result == null)
            ..._buildUploading()
          else if (result.alreadyUploaded)
            ..._buildAlreadyUploaded(result.document)
          else if (result.document.hasNoText)
            ..._buildNoText(result.document)
          else
            _buildReady(result.document),
        ],
      ),
    );
  }

  List<Widget> _buildUploading() {
    return [
      if (_isImage) ...[_buildPreview(double.infinity, 190), const SizedBox(height: 12)],
      _buildName(),
      const SizedBox(height: 4),
      const Text('Uploading and reading...', style: AppText.support),
      const SizedBox(height: 12),
      ClipRRect(
        borderRadius: BorderRadius.circular(3),
        child: const LinearProgressIndicator(
            minHeight: 5, color: AppColors.leaf, backgroundColor: AppColors.fill),
      ),
    ];
  }

  Widget _buildReady(Document document) {
    return Row(
      children: [
        _isImage ? _buildPreview(76, 64) : const IconTile(CupertinoIcons.doc_text, size: 64),
        const SizedBox(width: 14),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _buildName(),
              const SizedBox(height: 2),
              Row(
                children: [
                  const Icon(CupertinoIcons.checkmark, size: 15, color: AppColors.leaf),
                  const SizedBox(width: 6),
                  Text('Ready', style: AppText.support.copyWith(color: AppColors.leaf)),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(width: 8),
        AppButton(label: 'Open', look: ButtonLook.soft, onPressed: () => onOpen(document)),
      ],
    );
  }

  List<Widget> _buildNoText(Document document) {
    return [
      if (_isImage) ...[_buildPreview(double.infinity, 150), const SizedBox(height: 12)],
      _buildName(),
      const SizedBox(height: 10),
      NoteBox.warning(
        title: 'No readable text was found',
        text: document.isImage
            ? 'Questions about this file cannot be answered. You can still find it with Photos.'
            : 'Questions about this file cannot be answered.',
      ),
      const SizedBox(height: 12),
      Row(
        children: [
          if (document.isImage) ...[
            Expanded(
              child: AppButton(
                  label: 'Retake', icon: CupertinoIcons.camera, look: ButtonLook.soft, onPressed: onRetake),
            ),
            const SizedBox(width: 10),
          ],
          Expanded(child: AppButton(label: 'Open', look: ButtonLook.quiet, onPressed: () => onOpen(document))),
        ],
      ),
    ];
  }

  List<Widget> _buildAlreadyUploaded(Document document) {
    return [
      _buildNameWithIcon(),
      const SizedBox(height: 12),
      const NoteBox.info(
          title: 'Already in your library', text: 'This file was uploaded before, so nothing was added twice.'),
      const SizedBox(height: 12),
      AppButton(label: 'Open', look: ButtonLook.quiet, onPressed: () => onOpen(document)),
    ];
  }

  List<Widget> _buildError(ApiException error) {
    // A refused file will be refused again, so only connection problems can be retried.
    final isOffline = error.problem == ApiProblem.offline;
    return [
      _buildNameWithIcon(),
      const SizedBox(height: 12),
      NoteBox.error(title: isOffline ? 'Can’t reach your server' : 'Not added', text: error.message),
      const SizedBox(height: 12),
      AppButton(
        label: isOffline ? 'Try again' : 'Choose another file',
        look: ButtonLook.soft,
        onPressed: isOffline ? onTryAgain : onChooseAnother,
      ),
    ];
  }

  Widget _buildName() =>
      Text(upload.filename, style: AppText.headline, maxLines: 2, overflow: TextOverflow.ellipsis);

  Widget _buildNameWithIcon() {
    return Row(
      children: [
        const IconTile(CupertinoIcons.doc_text, color: AppColors.inkSoft, background: AppColors.fill),
        const SizedBox(width: 14),
        Expanded(child: _buildName()),
      ],
    );
  }

  Widget _buildPreview(double width, double height) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppSizes.radiusTile),
      child: Image.file(
        upload.file,
        width: width,
        height: height,
        fit: BoxFit.cover,
        cacheWidth: 1000,
        excludeFromSemantics: true,
        errorBuilder: (context, error, stackTrace) =>
            Container(width: width, height: height, color: AppColors.fill),
      ),
    );
  }
}
