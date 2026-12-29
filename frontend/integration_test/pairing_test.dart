// Pairs the real app with a running backend. Use an empty test backend, open to the network
// (HOST=0.0.0.0, own DATA_DIR), and this computer's network address, because localhost
// needs no pairing:
//   flutter test integration_test/pairing_test.dart -d <device> \
//     --dart-define=API_BASE_URL=http://192.168.1.10:3000 --dart-define=PAIR_CODE=123456
import 'dart:convert';
import 'dart:io';

import 'package:finalproject_aidocument/main.dart' as app;
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:finalproject_aidocument/services/pairing.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

import 'app_test.dart' show waitFor;

const code = String.fromEnvironment('PAIR_CODE');
const greenPixel =
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M/wHwAEBgIApD5fRAAAAABJRU5ErkJggg==';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const api = ApiService();

  testWidgets('type the code, then use the app and see a photo', (tester) async {
    await app.main();
    await waitFor(tester, find.text('Connect this phone'));
    await tester.pump(const Duration(seconds: 3)); // time to look at the screen
    await tester.enterText(find.byType(TextField), code);
    await tester.pump();
    await tester.tap(find.text('Connect'));
    await waitFor(tester, find.text('Ask your documents'));

    // The key was really saved on the phone
    Pairing.reset();
    await Pairing.load();
    final file = File('${Directory.systemTemp.path}/pairing-test.png')
      ..writeAsBytesSync(base64Decode(greenPixel));
    addTearDown(file.deleteSync);
    final photo = (await api.uploadFile(file)).document;
    addTearDown(() => api.deleteFile(photo.id));

    await tester.tap(find.text('Library'));
    await waitFor(tester, find.text('pairing-test.png'));
    await tester.pump(const Duration(seconds: 2));
    expect(find.byIcon(CupertinoIcons.photo), findsNothing); // shown when a photo cannot be loaded
  });
}
