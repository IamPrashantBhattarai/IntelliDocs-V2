# IntelliDocs app

Flutter app for IntelliDocs. Setup and run commands are in the [main README](../README.md).

## Where things are

| Folder or file | What it does |
|---|---|
| `lib/main.dart` | Starts the app |
| `lib/config.dart` | Address of the backend |
| `lib/theme.dart` | All colours, text styles and sizes |
| `lib/models.dart` | What the backend sends: `Document`, `Source`, `BotReply` ... |
| `lib/conversation.dart` | What the Ask screen shows: `Exchange` (question and answer) and `Upload` |
| `lib/services/api_service.dart` | Every request to the backend |
| `lib/services/log.dart` | Debug messages |
| `lib/screens/` | One file for each full screen |
| `lib/sheets/` | Panels that slide up from the bottom |
| `lib/widgets/` | Parts used by several screens |

`HomeScreen` holds the bottom bar, the pickers and the two tabs, `AskScreen` and `LibraryScreen`.
`DocumentScreen` opens on top of them.

## Finding a problem

Run `flutter run` and read the messages. Each one starts with the part of the app it comes from:

```
[Api] POST /api/process-input/0 -> 200
[Ask] answered with Answers, 1 sources
```

| What you see | Where to look |
|---|---|
| `-> no reply` | The backend is not running, or `API_BASE_URL` is wrong |
| `-> 4xx` or `5xx` | The backend refused the request; read its terminal |
| `-> 200` but the screen is wrong | The screen or widget with the same name as the message |
| Wrong colour, size or spacing | `lib/theme.dart` |

Messages are printed in debug builds only. They never contain questions, answers or document text.

## Tests

```bash
flutter analyze
flutter test                                    # every screen, with a pretend backend
flutter test integration_test -d <device id>    # the real app, with the backend running
```
