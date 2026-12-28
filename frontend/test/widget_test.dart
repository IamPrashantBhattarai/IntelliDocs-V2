import 'dart:convert';
import 'dart:io';

import 'package:finalproject_aidocument/main.dart';
import 'package:finalproject_aidocument/models.dart';
import 'package:finalproject_aidocument/services/api_service.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

http.Response json(Object body, [int status = 200]) => http.Response.bytes(
    utf8.encode(jsonEncode(body)), status,
    headers: {'content-type': 'application/json'});

Map<String, dynamic> document(String name, {List<String> warnings = const []}) => {
      'public_id': 'id-$name',
      'filename': name,
      'url': 'http://localhost:3000/api/files/id-$name/content',
      'format': name.split('.').last,
      'pages': 3,
      'created_at': '2026-12-10T08:00:00+00:00',
      'warnings': warnings,
    };

const noText = 'No readable text was found, so questions about this file cannot be answered.';

/// Pretends to be the backend and remembers what it was asked.
class FakeBackend {
  List<Map<String, dynamic>> files = [];
  http.Response Function()? answer; // reply to a question
  http.Response Function()? upload; // reply to an upload
  bool isOffline = false;
  final List<http.Request> questions = [];
  final List<String> deleted = [];

  Future<http.Response> handle(http.Request request) async {
    if (isOffline) throw const SocketException('refused');
    final path = request.url.path;
    if (request.method == 'DELETE') {
      final id = path.split('/').last;
      deleted.add(id);
      files.removeWhere((f) => f['public_id'] == id);
      return json({'message': 'File deleted'});
    }
    if (path == '/api/files') return json({'files': files});
    if (path == '/api/upload') return upload!();
    questions.add(request);
    return answer!();
  }

  Future<void> run(Future<void> Function() body) => http.runWithClient(body, () => MockClient(handle));
}

Future<void> openApp(WidgetTester tester) async {
  tester.view.physicalSize = const Size(393 * 3, 852 * 3); // iPhone size
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(const ChatApp());
  await tester.pumpAndSettle();
}

Future<void> send(WidgetTester tester, String text) async {
  await tester.enterText(find.byType(TextField), text);
  await tester.pump();
  await tester.tap(find.byIcon(CupertinoIcons.arrow_up));
  await tester.pumpAndSettle();
}

Future<void> openLibrary(WidgetTester tester) async {
  await tester.tap(find.text('Library'));
  await tester.pumpAndSettle();
}

Map<String, dynamic> answerWithSource(String text) => {
      'model': 'text_retrieval',
      'response': text,
      'sources': [
        {
          'number': 1,
          'public_id': 'id-land.pdf',
          'filename': 'land.pdf',
          'url': 'http://localhost:3000/x',
          'format': 'pdf',
          'page': 2,
          'snippet': 'कित्ता नम्बर ०००',
        }
      ],
    };

void main() {
  late FakeBackend backend;
  setUp(() => backend = FakeBackend());

  group('Ask', () {
    testWidgets('first use offers to add a document and shows examples', (tester) async {
      await backend.run(() => openApp(tester));
      expect(find.text('Ask your documents'), findsOneWidget);
      expect(find.text('Add your first document'), findsOneWidget);
      expect(find.text('What is my citizenship number?'), findsOneWidget);
    });

    testWidgets('an example question is sent when pressed', (tester) async {
      backend.answer = () => json(answerWithSource('It is 00 [1].'));
      await backend.run(() async {
        await openApp(tester);
        await tester.tap(find.text('What is my citizenship number?'));
        await tester.pumpAndSettle();
      });
      expect(backend.questions.single.body, contains('What is my citizenship number?'));
      expect(find.text('Ask your documents'), findsNothing);
    });

    testWidgets('answer shows its source, and the source opens the document', (tester) async {
      backend.files = [document('land.pdf')];
      backend.answer = () => json(answerWithSource('क्षेत्रफल **०-८-०-०** हो【1】'));
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'क्षेत्रफल कति हो?');
        expect(backend.questions.single.url.path, '/api/process-input/0');
        expect(find.text('From your documents'), findsOneWidget);
        expect(find.textContaining('Please check'), findsNothing); // only for unsure numbers
        expect(find.textContaining('क्षेत्रफल ०-८-०-० हो'), findsOneWidget); // no ** and no 【1】
        expect(find.text('Page 2'), findsOneWidget);

        await tester.tap(find.text('land.pdf'));
        await tester.pumpAndSettle();
        expect(find.text('Source 1'), findsOneWidget);
        expect(find.text('कित्ता नम्बर ०००'), findsOneWidget);

        await tester.tap(find.text('Open document'));
        await tester.pumpAndSettle();
        expect(find.text('Open PDF'), findsOneWidget);
      });
    });

    testWidgets('the chosen mode is sent to the backend', (tester) async {
      backend.answer = () => json({'model': 'freewill', 'response': 'Hello!'});
      await backend.run(() async {
        await openApp(tester);
        await tester.tap(find.text('Auto'));
        await tester.pumpAndSettle();
        for (final mode in AnswerMode.values) {
          expect(find.text(mode.description), findsOneWidget);
        }
        await tester.tap(find.text('Chat'));
        await tester.pumpAndSettle();
        await send(tester, 'hello');
      });
      expect(backend.questions.single.url.path, '/api/process-input/3');
      expect(find.text('General answer, not from your files'), findsOneWidget);
    });

    testWidgets('photo results show every file name', (tester) async {
      backend.answer = () => json({
            'model': 'image_retrieval',
            'response': ['http://localhost:3000/a', 'http://localhost:3000/b'],
            'results': [document('front.jpg'), document('back.jpg')],
          });
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'show my citizenship');
      });
      expect(find.text('From your photos'), findsOneWidget);
      expect(find.text('front.jpg'), findsOneWidget);
      expect(find.text('back.jpg'), findsOneWidget);
    });

    testWidgets('photo search without any photos shows the message', (tester) async {
      backend.answer = () =>
          json({'model': 'image_retrieval', 'response': 'No images have been uploaded yet.', 'results': []});
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'show my citizenship');
      });
      expect(find.text('No images have been uploaded yet.'), findsOneWidget);
    });

    testWidgets('without a Groq key the closest passages are shown', (tester) async {
      backend.answer = () => json({...answerWithSource('No GROQ_API_KEY is set'), 'passages_only': true});
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'kitta number?');
      });
      expect(find.textContaining('without the Groq key'), findsOneWidget);
      expect(find.text('land.pdf, page 2'), findsOneWidget);
      expect(find.text('कित्ता नम्बर ०००'), findsOneWidget);
    });

    testWidgets('a number that was hard to read must be checked', (tester) async {
      backend.answer = () => json({...answerWithSource('It is 00-23 [1].'), 'numbers_to_check': ['00-23']});
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'number?');
      });
      expect(find.text('Please check this number'), findsOneWidget);
      expect(find.textContaining('Compare with your document'), findsOneWidget);
    });

    testWidgets('missing key is explained in chat', (tester) async {
      backend.answer = () => json({'detail': 'Chat needs a Groq key. Add GROQ_API_KEY to backend/.env'}, 503);
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'hello');
      });
      expect(find.text('Chat needs a key'), findsOneWidget);
      expect(find.textContaining('Add GROQ_API_KEY'), findsOneWidget);
    });

    testWidgets('offline question can be tried again', (tester) async {
      backend.isOffline = true;
      backend.answer = () => json(answerWithSource('It works [1]'));
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'hello');
        expect(find.text('Can’t reach your server'), findsOneWidget);
        backend.isOffline = false;
        await tester.tap(find.text('Try again'));
        await tester.pumpAndSettle();
      });
      expect(find.text('Can’t reach your server'), findsNothing);
      expect(find.textContaining('It works'), findsOneWidget);
    });

    testWidgets('blank messages are not sent', (tester) async {
      await backend.run(() async {
        await openApp(tester);
        await send(tester, '   ');
      });
      expect(backend.questions, isEmpty);
    });

    testWidgets('the conversation is kept when visiting the library', (tester) async {
      backend.answer = () => json({'model': 'freewill', 'response': 'Hello!'});
      await backend.run(() async {
        await openApp(tester);
        await send(tester, 'hi there');
        await openLibrary(tester);
        await tester.tap(find.text('Ask'));
        await tester.pumpAndSettle();
      });
      expect(find.text('hi there'), findsOneWidget);
    });
  });

  group('Library', () {
    testWidgets('lists files and photos, and filters them', (tester) async {
      backend.files = [document('land.pdf'), document('card.jpg'), document('blur.png', warnings: [noText])];
      await backend.run(() async {
        await openApp(tester);
        await openLibrary(tester);
        expect(find.text('land.pdf'), findsOneWidget);
        expect(find.text('3 pages · 10 Dec 2026'), findsOneWidget);
        expect(find.text('card.jpg'), findsOneWidget);
        expect(find.text('No text found'), findsOneWidget);

        await tester.tap(find.text('Photos').first);
        await tester.pumpAndSettle();
        expect(find.text('land.pdf'), findsNothing);
        expect(find.text('card.jpg'), findsOneWidget);
      });
    });

    testWidgets('empty library offers to add a document', (tester) async {
      await backend.run(() async {
        await openApp(tester);
        await openLibrary(tester);
        expect(find.text('No documents yet'), findsOneWidget);
        await tester.tap(find.text('Add a document'));
        await tester.pumpAndSettle();
      });
      for (final choice in ['Take a photo', 'Photo library', 'Files']) {
        expect(find.text(choice), findsOneWidget);
      }
    });

    testWidgets('offline library can be tried again', (tester) async {
      backend.isOffline = true;
      backend.files = [document('land.pdf')];
      await backend.run(() async {
        await openApp(tester);
        await openLibrary(tester);
        expect(find.text('Can’t reach your server'), findsOneWidget);
        backend.isOffline = false;
        await tester.tap(find.text('Try again'));
        await tester.pumpAndSettle();
      });
      expect(find.text('land.pdf'), findsOneWidget);
    });

    testWidgets('details, cancel and delete', (tester) async {
      backend.files = [document('land.pdf')];
      await backend.run(() async {
        await openApp(tester);
        await openLibrary(tester);
        await tester.tap(find.text('land.pdf'));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Details'));
        await tester.pumpAndSettle();
        expect(find.text('PDF file'), findsOneWidget);
        await tester.tap(find.text('Done'));
        await tester.pumpAndSettle();

        await tester.tap(find.text('Delete'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Cancel'));
        await tester.pumpAndSettle();
        expect(backend.deleted, isEmpty);

        await tester.tap(find.text('Delete'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Delete document'));
        await tester.pumpAndSettle();
      });
      expect(backend.deleted, ['id-land.pdf']);
      expect(find.text('No documents yet'), findsOneWidget); // back in the library, loaded again
    });
  });

  testWidgets('every screen still fits with very large text', (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    backend.files = [document('land.pdf'), document('card.jpg'), document('blur.png', warnings: [noText])];
    backend.answer = () => json(answerWithSource('It is 00 [1].'));
    // Text that does not fit throws an exception, which fails this test.
    await backend.run(() async {
      await openApp(tester);
      await send(tester, 'hello');
      await tester.tap(find.text('Auto'));
      await tester.pumpAndSettle();
      await tester.tapAt(const Offset(200, 20)); // close the sheet
      await tester.pumpAndSettle();
      await openLibrary(tester);
      await tester.tap(find.text('land.pdf'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Details'));
      await tester.pumpAndSettle();
    });
  });

  group('ApiService upload', () {
    late File file;
    setUp(() {
      file = File('${Directory.systemTemp.createTempSync().path}/note.txt')..writeAsStringSync('hello');
    });
    tearDown(() => file.parent.deleteSync(recursive: true));

    test('returns the document and whether it was there before', () async {
      backend.upload = () => json({...document('note.txt', warnings: [noText]), 'already_uploaded': true});
      await backend.run(() async {
        final result = await const ApiService().uploadFile(file);
        expect(result.alreadyUploaded, isTrue);
        expect(result.document.filename, 'note.txt');
        expect(result.document.hasNoText, isTrue);
      });
    });

    test('a rejected file is an error, not a success', () async {
      backend.upload = () => json({'detail': 'The file is empty.'}, 422);
      await backend.run(() async {
        await expectLater(
            const ApiService().uploadFile(file),
            throwsA(isA<ApiException>()
                .having((e) => e.message, 'message', 'The file is empty.')
                .having((e) => e.problem, 'problem', ApiProblem.refused)));
      });
    });
  });
}
