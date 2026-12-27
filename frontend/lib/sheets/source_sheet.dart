import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../models.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'app_sheet.dart';

/// Shows the text an answer came from. Returns true if "Open document" was pressed.
Future<bool?> showSourceSheet(BuildContext context, Source source) {
  return showAppSheet<bool>(
    context,
    (context) => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SheetTitle('Source ${source.number}', showDone: true),
        Row(
          children: [
            if (source.isImage)
              RemotePhoto(source.url, width: 128, height: 80)
            else
              const IconTile(CupertinoIcons.doc_text, size: 64),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(source.filename, style: AppText.headline, maxLines: 2, overflow: TextOverflow.ellipsis),
                  const SizedBox(height: 4),
                  Text('Page ${source.page}', style: AppText.support),
                ],
              ),
            ),
          ],
        ),
        const SizedBox(height: 20),
        Padding(
          padding: const EdgeInsets.only(left: 4, bottom: 8),
          child: Text('Text the answer came from', style: AppText.support.copyWith(fontWeight: FontWeight.w600)),
        ),
        AppCard(
          radius: AppSizes.radiusList,
          child: SelectionArea(
            child: Text(source.snippet, style: AppText.forContent(AppText.body, source.snippet)),
          ),
        ),
        const Padding(
          padding: EdgeInsets.fromLTRB(4, 10, 4, 18),
          child: Text('This text was read automatically from the page and may contain small mistakes.',
              style: AppText.caption),
        ),
        AppButton(
          label: 'Open document',
          icon: CupertinoIcons.doc_text,
          onPressed: () => Navigator.pop(context, true),
        ),
      ],
    ),
  );
}
