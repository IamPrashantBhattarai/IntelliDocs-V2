import 'package:flutter/cupertino.dart';

import '../theme.dart';
import '../widgets/common.dart';
import 'app_sheet.dart';

enum AddChoice { camera, photoLibrary, files }

/// "Add a document". Returns where the document should come from, or null.
Future<AddChoice?> showAddDocumentSheet(BuildContext context) {
  return showAppSheet<AddChoice>(
    context,
    (context) => Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SheetTitle('Add a document'),
        GroupedList(rows: [
          _buildOption(context, AddChoice.camera, CupertinoIcons.camera, 'Take a photo',
              'Lay the page flat, in good light.'),
          _buildOption(context, AddChoice.photoLibrary, CupertinoIcons.photo, 'Photo library',
              'Choose a photo you already have.'),
          _buildOption(context, AddChoice.files, CupertinoIcons.doc_text, 'Files',
              'Choose a PDF, image or text file.'),
        ]),
        const Padding(
          padding: EdgeInsets.fromLTRB(4, 12, 4, 0),
          child: Text('PDF, JPG, PNG, WEBP or TXT, up to 20 MB.', style: AppText.caption),
        ),
      ],
    ),
  );
}

Widget _buildOption(BuildContext context, AddChoice choice, IconData icon, String title, String description) {
  return SheetOption(
    leading: IconTile(icon),
    title: title,
    description: description,
    trailing: chevron,
    onPressed: () => Navigator.pop(context, choice),
  );
}
