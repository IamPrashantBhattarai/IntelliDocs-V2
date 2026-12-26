import 'dart:convert';
import 'dart:io';

import 'package:finalproject_aidocument/main.dart';
import 'package:finalproject_aidocument/screens/gallery_screen.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

http.Response json(Object body, [int status = 200]) => http.Response.bytes(
    utf8.encode(jsonEncode(body)), status,
    headers: {'content-type': 'application/json'});

/// Runs [body] with every HTTP request answered by [server].
Future<void> withServer(
        Future<http.Response> Function(http.Request) server,
        Future<void> Function() body) =>
    http.runWithClient(body, () => MockClient(server));

Future<void> send(WidgetTester tester, String text) async {
  await tester.enterText(find.byType(TextField), text);
  await tester.tap(find.byIcon(Icons.send));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('starts with an empty chat and four modes', (tester) async {
    await tester.pumpWidget(ChatApp());
    expect(find.text('IntelliDocs'), findsOneWidget);
    for (final mode in ['Automode', 'Text_Extract', 'Image_Retriev', 'Freewill']) {
      expect(find.text(mode), findsOneWidget);
    }
  });

  testWidgets('shows the answer with its sources', (tester) async {
    late http.Request sent;
    await withServer((request) async {
      sent = request;
      return json({
        'model': 'text_retrieval',
        'response': 'नागरिकता नम्बर १२-३४ [1]',
        'sources': [
          {'number': 1, 'filename': 'card.jpg', 'page': 1}
        ],
      });
    }, () async {
      await tester.pumpWidget(ChatApp());
      await send(tester, 'citizenship number?');
    });
    expect(sent.url.path, '/api/process-input/0');
    expect(sent.body, contains('citizenship number?'));
    expect(find.text('citizenship number?'), findsOneWidget);
    expect(find.textContaining('नागरिकता नम्बर १२-३४ [1]'), findsOneWidget);
    expect(find.textContaining('[1] card.jpg, page 1'), findsOneWidget);
    expect(find.text('🤔 Thinking...'), findsNothing);
  });

  testWidgets('the selected mode is sent to the server', (tester) async {
    late String path;
    await withServer((request) async {
      path = request.url.path;
      return json({'response': 'hi'});
    }, () async {
      await tester.pumpWidget(ChatApp());
      await tester.tap(find.byIcon(Icons.personal_injury_rounded));
      await send(tester, 'hello');
    });
    expect(path, '/api/process-input/3');
  });

  testWidgets('blank messages are not sent', (tester) async {
    var calls = 0;
    await withServer((request) async {
      calls++;
      return json({'response': ''});
    }, () async {
      await tester.pumpWidget(ChatApp());
      await send(tester, '   ');
    });
    expect(calls, 0);
  });

  testWidgets('server errors are shown with their reason', (tester) async {
    await withServer(
        (request) async => json({'detail': 'Chat needs a Groq key.'}, 503),
        () async {
      await tester.pumpWidget(ChatApp());
      await send(tester, 'hello');
    });
    expect(find.text('⚠️ Chat needs a Groq key.'), findsOneWidget);
  });

  testWidgets('says so when the backend is not running', (tester) async {
    await withServer(
        (request) async => throw const SocketException('refused'), () async {
      await tester.pumpWidget(ChatApp());
      await send(tester, 'hello');
    });
    expect(find.textContaining('Is the backend running?'), findsOneWidget);
  });

  testWidgets('gallery lists saved documents by name', (tester) async {
    await withServer(
        (request) async => json({
              'files': [
                {
                  'public_id': 'a1',
                  'url': 'http://localhost:3000/api/files/a1/content',
                  'filename': 'marksheet.pdf',
                  'format': 'pdf'
                }
              ]
            }), () async {
      await tester.pumpWidget(MaterialApp(home: GalleryScreen(files: [])));
      await tester.pumpAndSettle();
    });
    expect(find.text('marksheet.pdf'), findsOneWidget);
  });

  testWidgets('gallery explains a failed load', (tester) async {
    await withServer((request) async => http.Response('oops', 500), () async {
      await tester.pumpWidget(MaterialApp(home: GalleryScreen(files: [])));
      await tester.pumpAndSettle();
    });
    expect(find.text('The server failed (error 500).'), findsOneWidget);
  });

  group('upload', () {
    late File file;
    setUp(() {
      file = File('${Directory.systemTemp.createTempSync().path}/note.txt')
        ..writeAsStringSync('hello');
    });
    tearDown(() => file.parent.deleteSync(recursive: true));

    test('returns the server message and warnings', () async {
      late http.Request sent;
      await withServer((request) async {
        sent = request;
        return json({
          'message': 'File uploaded',
          'warnings': ['No readable text was found.']
        });
      }, () async {
        expect(await const ApiService().uploadFile(file),
            'File uploaded\nNo readable text was found.');
      });
      expect(sent.url.path, '/api/upload');
      expect(sent.body, contains('filename="note.txt"'));
    });

    test('a rejected file is an error, not a success', () async {
      await withServer(
          (request) async => json({'detail': 'The file is empty.'}, 422),
          () async {
        await expectLater(
            const ApiService().uploadFile(file),
            throwsA(isA<ApiException>().having(
                (e) => e.message, 'message', 'The file is empty.')));
      });
    });
  });
}
