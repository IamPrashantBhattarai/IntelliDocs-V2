import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'screens/pair_screen.dart';
import 'services/pairing.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized(); // needed to read files before the app starts
  await Pairing.load();
  runApp(const ChatApp());
}

class ChatApp extends StatelessWidget {
  const ChatApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'IntelliDocs',
      theme: appTheme,
      home: ValueListenableBuilder(
        valueListenable: Pairing.isNeeded,
        builder: (context, isNeeded, _) => isNeeded ? const PairScreen() : const HomeScreen(),
      ),
    );
  }
}
