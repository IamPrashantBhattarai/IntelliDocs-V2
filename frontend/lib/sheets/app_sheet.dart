import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../theme.dart';

/// Opens a sheet from the bottom of the screen, with the app's look.
/// Returns what the sheet passes to Navigator.pop, or null if it is swiped away.
Future<T?> showAppSheet<T>(BuildContext context, WidgetBuilder builder) {
  return showModalBottomSheet<T>(
    context: context,
    backgroundColor: AppColors.ground,
    barrierColor: AppColors.ink.withValues(alpha: 0.38),
    showDragHandle: true,
    isScrollControlled: true, // lets the sheet grow with large text sizes
    useSafeArea: true,
    // Never the full height, so there is always room above the sheet to tap and close it.
    constraints: BoxConstraints(maxWidth: 640, maxHeight: MediaQuery.sizeOf(context).height * 0.9),
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(AppSizes.radiusSheet)),
    ),
    builder: (context) => SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(AppSizes.side, 0, AppSizes.side, 16),
        child: builder(context),
      ),
    ),
  );
}

/// Title of a sheet, with an optional Done button.
class SheetTitle extends StatelessWidget {
  final String title;
  final bool showDone;
  const SheetTitle(this.title, {super.key, this.showDone = false});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 4, bottom: 8),
      child: Row(
        children: [
          Expanded(child: Text(title, style: AppText.sheetTitle)),
          if (showDone)
            CupertinoButton(
              padding: const EdgeInsets.symmetric(horizontal: 4),
              onPressed: () => Navigator.pop(context),
              child: Text('Done', style: AppText.headline.copyWith(color: AppColors.leaf)),
            )
          else
            const SizedBox(height: 44),
        ],
      ),
    );
  }
}

/// One choice in a sheet: icon, title and explanation.
class SheetOption extends StatelessWidget {
  final Widget leading;
  final String title;
  final String description;
  final Widget trailing;
  final VoidCallback onPressed;

  const SheetOption({
    super.key,
    required this.leading,
    required this.title,
    required this.description,
    required this.trailing,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    return CupertinoButton(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      onPressed: onPressed,
      child: Row(
        children: [
          leading,
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: AppText.headline),
                Text(description, style: AppText.support),
              ],
            ),
          ),
          const SizedBox(width: 12),
          trailing,
        ],
      ),
    );
  }
}
