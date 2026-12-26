/// Backend base URL. Override at run time, e.g.:
///   flutter run --dart-define=API_BASE_URL=http://192.168.1.10:3000
/// Android emulator: http://10.0.2.2:3000 · iOS simulator / desktop: http://localhost:3000
const String apiBaseUrl =
    String.fromEnvironment('API_BASE_URL', defaultValue: 'http://localhost:3000');
