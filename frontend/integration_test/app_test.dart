// Drives the real app against a running backend (start backend/main.py first):
//   flutter test integration_test -d <device>
import 'dart:io';

import 'package:finalproject_aidocument/main.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

/// Waits up to 60 s, because the backend loads its models on first use.
Future<void> waitFor(WidgetTester tester, Finder finder) async {
  for (var i = 0; i < 120 && finder.evaluate().isEmpty; i++) {
    await tester.pump(const Duration(milliseconds: 500));
  }
  expect(finder, findsWidgets);
  await tester.pump(const Duration(milliseconds: 600)); // let animations finish
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  const api = ApiService();
  const name = 'intellidocs-app-test.txt';

  Future<void> removeTestFile() async {
    for (final document in await api.listFiles()) {
      if (document.filename == name) await api.deleteFile(document.id);
    }
  }

  testWidgets('ask about a document, open its source, then delete it', (tester) async {
    final file = File('${Directory.systemTemp.path}/$name')
      ..writeAsStringSync('The zebra locker code at the test gym is 7291.');
    addTearDown(() async {
      await removeTestFile();
      file.deleteSync();
    });
    await api.uploadFile(file);

    await tester.pumpWidget(const ChatApp());
    await waitFor(tester, find.text('Auto'));
    await tester.tap(find.text('Auto'));
    await waitFor(tester, find.text('Answers'));
    await tester.tap(find.text('Answers'));
    await waitFor(tester, find.text('Ask your documents'));

    await tester.enterText(find.byType(TextField), 'What is the zebra locker code at the gym?');
    await tester.pump();
    await tester.tap(find.byIcon(CupertinoIcons.arrow_up));
    await waitFor(tester, find.textContaining('7291'));
    FocusManager.instance.primaryFocus?.unfocus();
    await tester.pump(const Duration(seconds: 1));

    await tester.tap(find.textContaining(name).first);
    await waitFor(tester, find.text('Text the answer came from'));
    await tester.tap(find.text('Open document'));
    await waitFor(tester, find.text('Open TXT'));

    await tester.tap(find.text('Delete'));
    await waitFor(tester, find.text('Delete document'));
    await tester.tap(find.text('Delete document'));
    await waitFor(tester, find.text('Library'));
    expect((await api.listFiles()).where((d) => d.filename == name), isEmpty);
  });
}
