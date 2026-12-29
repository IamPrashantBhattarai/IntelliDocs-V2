import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

import '../config.dart';
import 'log.dart';

/// This phone's own key for the backend. The phone gets it once, in exchange for the
/// 6-digit code the backend shows, and sends it with every request.
class Pairing {
  /// True when the backend refused this phone. The app then shows the PairScreen.
  static final isNeeded = ValueNotifier(false);

  static String? _key;

  /// The header for a request to [url]. Only our own backend may see the key, so for
  /// other addresses (photos on Cloudinary) this is empty.
  static Map<String, String> headersFor(String url) =>
      _key != null && url.startsWith('$apiBaseUrl/') ? {'Authorization': 'Bearer $_key'} : const {};

  /// Reads the saved key. Called once, before the app starts.
  static Future<void> load() async {
    try {
      final file = await _file();
      if (file.existsSync()) _key = file.readAsStringSync();
      log('Pairing', _key == null ? 'no saved key' : 'saved key loaded');
    } on Exception catch (e) {
      log('Pairing', 'loading failed: ${e.runtimeType}');
    }
  }

  static Future<void> save(String key) async {
    _key = key;
    try {
      final file = await _file();
      file.parent.createSync(recursive: true);
      file.writeAsStringSync(key);
      log('Pairing', 'key saved');
    } on Exception catch (e) {
      // The app works until it is closed; then the phone must be paired again.
      log('Pairing', 'saving failed: ${e.runtimeType}');
    }
    isNeeded.value = false;
  }

  static Future<File> _file() async =>
      File(p.join((await getApplicationSupportDirectory()).path, 'backend_key.txt'));

  /// Forgets the key in memory, like a new start of the app.
  @visibleForTesting
  static void reset() {
    _key = null;
    isNeeded.value = false;
  }
}
