import 'dart:convert';
import 'dart:io';

import 'package:finalproject_aidocument/config.dart';
import 'package:finalproject_aidocument/main.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:finalproject_aidocument/services/pairing.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

http.Response json(Object body, [int status = 200]) =>
    http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json'});

/// A backend that only accepts the code 123456 and the key it gives for it.
Future<http.Response> backend(http.Request request) async {
  if (request.url.path == '/api/pair') {
    return request.body.contains('123456')
        ? json({'key': 'secret-key'})
        : json({'detail': 'That code is not right. Tries left: 4.'}, 403);
  }
  if (request.headers['Authorization'] != 'Bearer secret-key') return json({'detail': 'Not paired.'}, 401);
  return json({'files': []});
}

Future<void> run(Future<void> Function() body) => http.runWithClient(body, () => MockClient(backend));

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const pathProvider = MethodChannel('plugins.flutter.io/path_provider');
  final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
  late Directory folder;

  setUp(() {
    folder = Directory.systemTemp.createTempSync();
    messenger.setMockMethodCallHandler(pathProvider, (_) async => folder.path);
    Pairing.reset();
  });
  tearDown(() {
    messenger.setMockMethodCallHandler(pathProvider, null);
    folder.deleteSync(recursive: true);
    Pairing.reset();
  });

  testWidgets('a new phone asks for the code, explains a wrong one, then opens the app', (tester) async {
    await run(() async {
      await tester.pumpWidget(const ChatApp());
      await tester.pumpAndSettle();
      expect(find.text('Connect this phone'), findsOneWidget);

      await tester.enterText(find.byType(TextField), '12345'); // too short, so the button does nothing
      await tester.pump();
      await tester.tap(find.text('Connect'));
      await tester.pumpAndSettle();
      expect(find.text('Not connected'), findsNothing);

      await tester.enterText(find.byType(TextField), '999999');
      await tester.pump();
      await tester.tap(find.text('Connect'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Tries left: 4'), findsOneWidget);

      await tester.enterText(find.byType(TextField), '123456');
      await tester.pump();
      await tester.tap(find.text('Connect'));
      await tester.pumpAndSettle();
      expect(find.text('Connect this phone'), findsNothing);
      expect(find.text('Ask your documents'), findsOneWidget);
    });
  });

  testWidgets('the code screen fits with very large text', (tester) async {
    tester.view.physicalSize = const Size(393 * 3, 852 * 3);
    tester.view.devicePixelRatio = 3;
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.view.reset);
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await run(() async {
      await tester.pumpWidget(const ChatApp());
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), '999999');
      await tester.pumpAndSettle();
      expect(find.text('Connect this phone'), findsOneWidget);
    });
  });

  test('the key is still known after the app is closed and opened', () async {
    await run(() => const ApiService().pair('123456'));
    Pairing.reset();
    await expectLater(run(() => const ApiService().listFiles()), throwsA(isA<ApiException>()));
    expect(Pairing.isNeeded.value, isTrue);
    await Pairing.load();
    await run(() async => expect(await const ApiService().listFiles(), isEmpty));
  });

  test('the key is only sent to our own backend', () async {
    await Pairing.save('secret-key');
    expect(Pairing.headersFor('$apiBaseUrl/api/files/1/content'), {'Authorization': 'Bearer secret-key'});
    expect(Pairing.headersFor('https://res.cloudinary.com/x/card.jpg'), isEmpty);
    expect(Pairing.headersFor('$apiBaseUrl.evil.example/x'), isEmpty);
  });
}
