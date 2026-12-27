import 'dart:io';

import 'package:finalproject_aidocument/conversation.dart';
import 'package:finalproject_aidocument/models.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:finalproject_aidocument/widgets/upload_view.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'widget_test.dart' show document, noText;

/// Shows one upload card and returns the names of the buttons that were pressed.
Future<List<String>> show(WidgetTester tester, Upload upload) async {
  final pressed = <String>[];
  await tester.pumpWidget(MaterialApp(
    home: Scaffold(
      body: SingleChildScrollView(
        child: UploadView(
          upload: upload,
          onTryAgain: () => pressed.add('try again'),
          onRetake: () => pressed.add('retake'),
          onChooseAnother: () => pressed.add('choose another'),
          onOpen: (document) => pressed.add('open ${document.filename}'),
        ),
      ),
    ),
  ));
  return pressed;
}

UploadResult result(String name, {List<String> warnings = const [], bool already = false}) =>
    UploadResult(Document.fromJson(document(name, warnings: warnings)), already);

void main() {
  testWidgets('uploading', (tester) async {
    await show(tester, Upload(File('/x/note.txt')));
    expect(find.text('note.txt'), findsOneWidget);
    expect(find.text('Uploading and reading...'), findsOneWidget);
  });

  testWidgets('ready', (tester) async {
    final pressed = await show(tester, Upload(File('/x/note.txt'))..result = result('note.txt'));
    expect(find.text('Ready'), findsOneWidget);
    await tester.tap(find.text('Open'));
    expect(pressed, ['open note.txt']);
  });

  testWidgets('photo without readable text can be taken again', (tester) async {
    final pressed =
        await show(tester, Upload(File('/x/bill.jpg'))..result = result('bill.jpg', warnings: [noText]));
    expect(find.text('No readable text was found'), findsOneWidget);
    await tester.tap(find.text('Retake'));
    expect(pressed, ['retake']);
  });

  testWidgets('already in the library', (tester) async {
    await show(tester, Upload(File('/x/note.txt'))..result = result('note.txt', already: true));
    expect(find.text('Already in your library'), findsOneWidget);
  });

  testWidgets('refused file: choose another one', (tester) async {
    final pressed = await show(tester,
        Upload(File('/x/a.pdf'))..error = const ApiException(ApiProblem.refused, 'The PDF is damaged.'));
    expect(find.text('Not added'), findsOneWidget);
    expect(find.text('The PDF is damaged.'), findsOneWidget);
    await tester.tap(find.text('Choose another file'));
    expect(pressed, ['choose another']);
  });

  testWidgets('offline: try again', (tester) async {
    final pressed = await show(
        tester, Upload(File('/x/a.pdf'))..error = const ApiException(ApiProblem.offline, 'Check the backend.'));
    await tester.tap(find.text('Try again'));
    expect(pressed, ['try again']);
  });
}
