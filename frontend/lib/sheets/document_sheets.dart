import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../models.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'app_sheet.dart';

/// Name, type, pages, date and warnings of a file.
Future<void> showDetailsSheet(BuildContext context, Document document) {
  return showAppSheet<void>(
    context,
    (context) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SheetTitle('Details', showDone: true),
        GroupedList(rows: [
          _buildDetail('Name', document.filename),
          _buildDetail('Type', '${document.format.toUpperCase()} ${document.isImage ? 'photo' : 'file'}'),
          _buildDetail('Pages', '${document.pages}'),
          _buildDetail('Added', formatDate(document.addedOn)),
          if (document.warnings.isEmpty) _buildDetail('Warnings', 'None'),
        ]),
        for (final warning in document.warnings) ...[
          const SizedBox(height: 12),
          NoteBox.warning(title: 'Warning', text: warning),
        ],
      ],
    ),
  );
}

Widget _buildDetail(String name, String value) {
  return Padding(
    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(name, style: AppText.bodySoft),
        const SizedBox(width: 20),
        Expanded(child: Text(value, textAlign: TextAlign.end, style: AppText.body)),
      ],
    ),
  );
}

/// Asks before deleting. Returns true only if "Delete document" was pressed.
Future<bool> confirmDelete(BuildContext context, Document document) async {
  final confirmed = await showAppSheet<bool>(
    context,
    (context) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SizedBox(height: 8),
        const Text('Delete this document?', textAlign: TextAlign.center, style: AppText.sheetTitle),
        const SizedBox(height: 8),
        Text(
          '${document.filename} will be removed from your server and from future answers. This cannot be undone.',
          textAlign: TextAlign.center,
          style: AppText.bodySoft,
        ),
        const SizedBox(height: 20),
        AppButton(
          label: 'Delete document',
          look: ButtonLook.danger,
          onPressed: () => Navigator.pop(context, true),
        ),
        const SizedBox(height: 10),
        AppButton(label: 'Cancel', look: ButtonLook.quiet, onPressed: () => Navigator.pop(context, false)),
      ],
    ),
  );
  return confirmed ?? false;
}
