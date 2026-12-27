import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../models.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'app_sheet.dart';

/// "How should I answer?" Returns the chosen mode, or null if nothing was chosen.
Future<AnswerMode?> showModeSheet(BuildContext context, AnswerMode current) {
  return showAppSheet<AnswerMode>(
    context,
    (context) => Column(
      children: [
        const SheetTitle('How should I answer?'),
        GroupedList(rows: [for (final mode in AnswerMode.values) _buildOption(context, mode, mode == current)]),
      ],
    ),
  );
}

Widget _buildOption(BuildContext context, AnswerMode mode, bool isCurrent) {
  return SheetOption(
    leading: isCurrent
        ? IconTile(mode.icon, color: Colors.white, background: AppColors.leaf)
        : IconTile(mode.icon),
    title: mode.label,
    description: mode.description,
    trailing: SizedBox(
      width: 22,
      child: isCurrent
          ? const Icon(CupertinoIcons.checkmark, size: 20, color: AppColors.leaf, semanticLabel: 'selected')
          : null,
    ),
    onPressed: () => Navigator.pop(context, mode),
  );
}
