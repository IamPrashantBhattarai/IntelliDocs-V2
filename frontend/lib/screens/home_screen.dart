import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import '../services/log.dart';
import '../sheets/add_document_sheet.dart';
import '../theme.dart';
import '../widgets/common.dart';
import 'ask_screen.dart';
import 'library_screen.dart';

/// Holds the two main screens (Ask and Library) and the bottom bar.
/// Adding a document starts here, because the + button is in the bottom bar.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  static const _askTab = 0;
  static const _libraryTab = 1;

  // The keys let this screen call methods of the two screens below.
  final _askKey = GlobalKey<AskScreenState>();
  final _libraryKey = GlobalKey<LibraryScreenState>();

  int _tab = _askTab;
  bool _hasDocuments = false;

  void _openTab(int tab) {
    log('Home', tab == _askTab ? 'open Ask' : 'open Library');
    FocusScope.of(context).unfocus(); // close the keyboard
    setState(() => _tab = tab);
    if (tab == _libraryTab) _libraryKey.currentState?.loadFiles();
  }

  // ---- adding a document ----------------------------------------------------------

  Future<void> _addDocument() async {
    final choice = await showAddDocumentSheet(context);
    if (choice == null) return; // the sheet was closed
    switch (choice) {
      case AddChoice.camera:
        await _pickImage(ImageSource.camera);
      case AddChoice.photoLibrary:
        await _pickImage(ImageSource.gallery);
      case AddChoice.files:
        await _pickFile();
    }
  }

  Future<void> _pickImage(ImageSource source) async {
    try {
      // Setting a quality makes iPhones deliver JPG. The backend cannot read their HEIC format.
      final photo = await ImagePicker().pickImage(source: source, imageQuality: 95);
      if (photo != null) await _upload(File(photo.path));
    } on PlatformException catch (e) {
      log('Home', 'picking a photo failed: ${e.code}');
      if (!mounted) return;
      showNotice(
          context,
          source == ImageSource.camera
              ? 'The camera is not available. Check the camera permission in Settings.'
              : 'Photos are not available. Check the photo permission in Settings.');
    }
  }

  Future<void> _pickFile() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['pdf', 'jpg', 'jpeg', 'png', 'webp', 'txt'],
      );
      final path = result?.files.single.path;
      if (path != null) await _upload(File(path));
    } on PlatformException catch (e) {
      log('Home', 'picking a file failed: ${e.code}');
      if (mounted) showNotice(context, 'The file could not be opened.');
    }
  }

  /// The Ask screen shows the progress, then the library is loaded again.
  Future<void> _upload(File file) async {
    if (!mounted) return;
    setState(() => _tab = _askTab);
    await _askKey.currentState?.uploadFile(file);
    await _libraryKey.currentState?.loadFiles();
  }

  // ---- layout -----------------------------------------------------------------------

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(
        // Keeps both screens alive, so the conversation is not lost when switching.
        index: _tab,
        children: [
          AskScreen(
            key: _askKey,
            hasDocuments: _hasDocuments,
            onAddDocument: _addDocument,
            onRetakePhoto: () => _pickImage(ImageSource.camera),
            onLibraryChanged: () => _libraryKey.currentState?.loadFiles(),
          ),
          LibraryScreen(
            key: _libraryKey,
            onAddDocument: _addDocument,
            onLoaded: (files) => setState(() => _hasDocuments = files.isNotEmpty),
          ),
        ],
      ),
      bottomNavigationBar: _buildBottomBar(),
    );
  }

  Widget _buildBottomBar() {
    return Container(
      decoration: const BoxDecoration(
        color: AppColors.surface,
        border: Border(top: BorderSide(color: AppColors.line)),
      ),
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 48, vertical: 4),
          child: Row(
            children: [
              Expanded(child: _buildTab('Ask', CupertinoIcons.chat_bubble, _askTab)),
              _buildAddButton(),
              Expanded(child: _buildTab('Library', CupertinoIcons.rectangle_stack, _libraryTab)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildTab(String label, IconData icon, int tab) {
    final isActive = _tab == tab;
    final color = isActive ? AppColors.leaf : AppColors.inkSoft;
    return Semantics(
      selected: isActive,
      child: CupertinoButton(
        padding: const EdgeInsets.symmetric(vertical: 4),
        onPressed: () => _openTab(tab),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 24, color: color),
            const SizedBox(height: 3),
            // Bar labels stay small on purpose, like in Apple's own apps.
            Text(label,
                textScaler: MediaQuery.textScalerOf(context).clamp(maxScaleFactor: 1.3),
                style: AppText.tab.copyWith(color: color)),
          ],
        ),
      ),
    );
  }

  Widget _buildAddButton() {
    return CupertinoButton(
      color: AppColors.leaf,
      borderRadius: BorderRadius.circular(22),
      padding: EdgeInsets.zero,
      minimumSize: const Size(60, 44),
      onPressed: _addDocument,
      child: const Icon(CupertinoIcons.plus, size: 24, color: Colors.white, semanticLabel: 'Add a document'),
    );
  }
}
