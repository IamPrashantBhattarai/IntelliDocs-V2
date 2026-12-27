import 'package:flutter/foundation.dart';

/// Prints one line to the debug console, for example: [Ask] question sent, mode Auto
///
/// Only in debug builds. Never log questions, answers or document text: they are private.
void log(String place, String message) {
  if (kDebugMode) debugPrint('[$place] $message');
}
