// Drives the real app against a running backend (start backend/main.py first):
//   flutter test integration_test -d <device>
import 'dart:io';

import 'package:finalproject_aidocument/config.dart';
import 'package:finalproject_aidocument/main.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:integration_test/integration_test.dart';

/// Waits up to 60 s, because the backend loads its models on first use.
Future<void> waitFor(WidgetTester tester, Finder finder) async {
  for (var i = 0; i < 120 && finder.evaluate().isEmpty; i++) {
    await tester.pump(const Duration(milliseconds: 500));
  }
  expect(finder, findsWidgets);
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const api = ApiService();
  const name = 'intellidocs-app-test.txt';

  Future<void> removeTestFile() async {
    for (final f in await api.listFiles()) {
      if (f['filename'] == name) {
        await http.delete(Uri.parse('$apiBaseUrl/api/files/${f['public_id']}'));
      }
    }
  }

  testWidgets('upload a document, ask about it, see it in the gallery',
      (tester) async {
    final file = File('${Directory.systemTemp.path}/$name')
      ..writeAsStringSync('The zebra locker code at the test gym is 7291.');
    addTearDown(() async {
      await removeTestFile();
      file.deleteSync();
    });
    await api.uploadFile(file);

    await tester.pumpWidget(ChatApp());
    await tester.tap(find.byIcon(Icons.description)); // documents mode
    await tester.enterText(
        find.byType(TextField), 'What is the zebra locker code at the gym?');
    await tester.tap(find.byIcon(Icons.send));
    await waitFor(tester, find.textContaining('7291'));
    expect(find.textContaining('$name, page 1'), findsOneWidget);

    // The logo's tap area sits above the Ink widget itself.
    await tester.tap(find.byWidgetPredicate((w) => w is Ink),
        warnIfMissed: false);
    await waitFor(tester, find.text(name));
  });
}
