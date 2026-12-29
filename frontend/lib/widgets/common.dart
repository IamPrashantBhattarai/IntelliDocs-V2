import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';

import '../services/pairing.dart';
import '../theme.dart';

/// Small building blocks used by more than one screen.

/// White rounded box with a soft shadow.
class AppCard extends StatelessWidget {
  final Widget child;
  final EdgeInsets padding;
  final double radius;

  const AppCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.radius = AppSizes.radiusCard,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: padding,
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(radius),
        boxShadow: cardShadow,
      ),
      child: child,
    );
  }
}

/// White box holding several rows with thin lines between them.
class GroupedList extends StatelessWidget {
  final List<Widget> rows;
  const GroupedList({super.key, required this.rows});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: EdgeInsets.zero,
      radius: AppSizes.radiusList,
      child: Column(
        children: [
          for (final (index, row) in rows.indexed) ...[
            if (index > 0) const Divider(height: 1, thickness: 1, indent: 16, color: AppColors.line),
            row,
          ],
        ],
      ),
    );
  }
}

enum ButtonLook { main, soft, quiet, danger }

/// The app's button, at least 50 high.
class AppButton extends StatelessWidget {
  final String label;
  final IconData? icon;
  final ButtonLook look;
  final VoidCallback? onPressed;

  const AppButton({
    super.key,
    required this.label,
    this.icon,
    this.look = ButtonLook.main,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    final (background, textColor) = switch (look) {
      ButtonLook.main => (AppColors.leaf, Colors.white),
      ButtonLook.soft => (AppColors.leafTint, AppColors.leafDark),
      ButtonLook.quiet => (AppColors.fill, AppColors.ink),
      ButtonLook.danger => (AppColors.red, Colors.white),
    };
    return CupertinoButton(
      color: background,
      borderRadius: BorderRadius.circular(AppSizes.radiusButton),
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
      minimumSize: const Size(44, 50),
      onPressed: onPressed,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          if (icon != null) ...[Icon(icon, size: 20, color: textColor), const SizedBox(width: 8)],
          Flexible(
            child: Text(label, textAlign: TextAlign.center, style: AppText.headline.copyWith(color: textColor)),
          ),
        ],
      ),
    );
  }
}

/// Coloured square with an icon.
class IconTile extends StatelessWidget {
  final IconData icon;
  final Color color;
  final Color background;
  final double size;

  const IconTile(
    this.icon, {
    super.key,
    this.color = AppColors.leafDark,
    this.background = AppColors.leafTint,
    this.size = 44,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppSizes.radiusTile),
      ),
      child: Icon(icon, size: size / 2, color: color),
    );
  }
}

/// Small green circle with a source number.
class NumberBadge extends StatelessWidget {
  final int number;
  const NumberBadge(this.number, {super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: const BoxConstraints(minWidth: 19, minHeight: 19),
      padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
      decoration: BoxDecoration(color: AppColors.leafTint, borderRadius: BorderRadius.circular(10)),
      child: Text(
        '$number',
        semanticsLabel: 'source $number',
        textAlign: TextAlign.center,
        style: AppText.tab.copyWith(fontSize: 12, color: AppColors.leafDark),
      ),
    );
  }
}

/// Coloured box with an icon, a title and an explanation.
class NoteBox extends StatelessWidget {
  final IconData icon;
  final String title;
  final String text;
  final Color color;
  final Color background;

  const NoteBox.warning({super.key, required this.title, required this.text})
      : icon = CupertinoIcons.exclamationmark_triangle,
        color = AppColors.amber,
        background = AppColors.amberTint;

  const NoteBox.error({super.key, required this.title, required this.text})
      : icon = CupertinoIcons.exclamationmark_triangle,
        color = AppColors.red,
        background = AppColors.redTint;

  const NoteBox.info({super.key, required this.title, required this.text})
      : icon = CupertinoIcons.info_circle,
        color = AppColors.inkSoft,
        background = AppColors.fill;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppSizes.radiusTile),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20, color: color),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: AppText.support.copyWith(color: color, fontWeight: FontWeight.w600)),
                const SizedBox(height: 2),
                Text(text, style: AppText.support.copyWith(color: AppColors.ink)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// A photo from the backend. It is decoded at the size it is shown, because full phone
/// photos would use too much memory in lists.
class RemotePhoto extends StatelessWidget {
  final String url;
  final double? width;
  final double? height;
  final String? label; // read aloud by VoiceOver
  final double radius;

  const RemotePhoto(this.url,
      {super.key, this.width, this.height, this.label, this.radius = AppSizes.radiusButton});

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: Container(
        width: width,
        height: height,
        color: AppColors.fill,
        child: LayoutBuilder(
          builder: (context, box) => Image.network(
            url,
            headers: Pairing.headersFor(url),
            fit: BoxFit.cover,
            width: box.maxWidth,
            height: box.maxHeight,
            cacheWidth: (box.maxWidth * MediaQuery.devicePixelRatioOf(context)).round(),
            semanticLabel: label,
            excludeFromSemantics: label == null,
            errorBuilder: (context, error, stackTrace) =>
                const Center(child: Icon(CupertinoIcons.photo, color: AppColors.inkSoft)),
          ),
        ),
      ),
    );
  }
}

/// Small picture of a photo, or a file icon for PDF and text files.
class DocumentThumbnail extends StatelessWidget {
  final String url;
  final bool isImage;
  const DocumentThumbnail({super.key, required this.url, required this.isImage});

  @override
  Widget build(BuildContext context) {
    if (!isImage) return const IconTile(CupertinoIcons.doc_text);
    return RemotePhoto(url, width: 44, height: 44, radius: 8);
  }
}

const chevron = Icon(CupertinoIcons.chevron_right, size: 16, color: AppColors.inkSoft);

/// Short message at the bottom of the screen.
void showNotice(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message), behavior: SnackBarBehavior.floating));
}

/// For example: 12 Dec 2026
String formatDate(DateTime? date) {
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  return date == null ? 'Unknown date' : '${date.day} ${months[date.month - 1]} ${date.year}';
}

String formatPages(int pages) => pages == 1 ? '1 page' : '$pages pages';
