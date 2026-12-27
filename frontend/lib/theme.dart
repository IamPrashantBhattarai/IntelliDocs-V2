import 'package:flutter/material.dart';

/// All colours, text styles and sizes of the app.
/// Change a value here and every screen follows.
class AppColors {
  static const leaf = Color(0xFF0A7A3A); // buttons, active tab, links
  static const leafDark = Color(0xFF07602D); // text on leafTint
  static const leafTint = Color(0xFFE3F2E8); // icon tiles, mode button
  static const question = Color(0xFFD9EDE0); // the user's question bubble
  static const questionText = Color(0xFF0B2D19);
  static const ground = Color(0xFFF6F8F6); // screen background
  static const surface = Color(0xFFFFFFFF); // cards, bottom bar
  static const fill = Color(0xFFEAEFEB); // quiet buttons
  static const line = Color(0xFFDFE6E1); // dividers
  static const ink = Color(0xFF121A15); // main text
  static const inkSoft = Color(0xFF56625A); // secondary text
  static const amber = Color(0xFF8A5300); // warnings
  static const amberTint = Color(0xFFFCF2DF);
  static const red = Color(0xFFB8261C); // errors, delete
  static const redTint = Color(0xFFFBEBE9);
}

/// The font is not set, so each phone uses its own system font (San Francisco on iPhone).
/// `height` is the line height divided by the font size.
class AppText {
  static const largeTitle = TextStyle(
      fontSize: 34, height: 41 / 34, fontWeight: FontWeight.w700, letterSpacing: -0.7, color: AppColors.ink);
  static const sheetTitle = TextStyle(
      fontSize: 22, height: 28 / 22, fontWeight: FontWeight.w700, letterSpacing: -0.3, color: AppColors.ink);
  static const section = TextStyle(
      fontSize: 20, height: 26 / 20, fontWeight: FontWeight.w700, letterSpacing: -0.2, color: AppColors.ink);
  static const headline = TextStyle(
      fontSize: 17, height: 22 / 17, fontWeight: FontWeight.w600, letterSpacing: -0.4, color: AppColors.ink);
  static const body = TextStyle(fontSize: 17, height: 25 / 17, letterSpacing: -0.4, color: AppColors.ink);
  static const bodySoft =
      TextStyle(fontSize: 17, height: 25 / 17, letterSpacing: -0.4, color: AppColors.inkSoft);
  static const support =
      TextStyle(fontSize: 15, height: 20 / 15, letterSpacing: -0.2, color: AppColors.inkSoft);
  static const caption =
      TextStyle(fontSize: 13, height: 18 / 13, letterSpacing: -0.1, color: AppColors.inkSoft);
  static const tab =
      TextStyle(fontSize: 11, height: 13 / 11, fontWeight: FontWeight.w600, letterSpacing: 0);

  static final _devanagari = RegExp(r'[\u0900-\u097F]');

  /// Nepali letters have marks above and below, so they need taller lines, and they are
  /// joined together, so their spacing must not be changed.
  static TextStyle forContent(TextStyle style, String text) =>
      _devanagari.hasMatch(text) ? style.copyWith(height: 30 / 17, letterSpacing: 0) : style;
}

class AppSizes {
  static const side = 20.0; // space at the left and right of every screen
  static const radiusTile = 12.0;
  static const radiusButton = 14.0;
  static const radiusList = 16.0;
  static const radiusCard = 20.0;
  static const radiusSheet = 28.0;
}

const cardShadow = [
  BoxShadow(color: Color(0x0A121A15), offset: Offset(0, 1), blurRadius: 2),
  BoxShadow(color: Color(0x0D121A15), offset: Offset(0, 6), blurRadius: 20),
];

final appTheme = ThemeData(
  colorScheme: ColorScheme.fromSeed(
    seedColor: AppColors.leaf,
    primary: AppColors.leaf,
    surface: AppColors.ground,
    error: AppColors.red,
  ),
  scaffoldBackgroundColor: AppColors.ground,
  splashFactory: NoSplash.splashFactory, // iPhone buttons fade, they have no ripple
  highlightColor: Colors.transparent,
  textSelectionTheme: const TextSelectionThemeData(cursorColor: AppColors.leaf),
);
