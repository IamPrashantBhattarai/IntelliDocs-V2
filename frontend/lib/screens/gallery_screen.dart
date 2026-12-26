import 'dart:io';
import 'package:flutter/material.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:http/http.dart' as http;
import '../services/api_service.dart';

class GalleryScreen extends StatefulWidget {
  final List<Map<String, dynamic>> files;

  GalleryScreen({required this.files});

  @override
  _GalleryScreenState createState() => _GalleryScreenState();
}

class _GalleryScreenState extends State<GalleryScreen> {
  static const _imageFormats = {'jpg', 'jpeg', 'png', 'webp'};

  List<String> savedImages = [];
  List<Map<String, dynamic>> savedDocuments = [];
  bool isLoading = true;
  String? error;

  @override
  void initState() {
    super.initState();
    _loadSavedFiles();
  }

  Future<void> _loadSavedFiles() async {
    try {
      final files = await const ApiService().listFiles();
      if (!mounted) return;
      setState(() {
        savedImages = [
          for (final f in files)
            if (_imageFormats.contains(f['format'])) f['url'] as String
        ];
        savedDocuments = [
          for (final f in files)
            if (!_imageFormats.contains(f['format'])) f
        ];
        isLoading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        error = e.message;
        isLoading = false;
      });
    }
  }

  /// Phones can only open local files, so download the document first.
  Future<void> _openDocument(Map<String, dynamic> file) async {
    String? problem;
    try {
      final response = await http.get(Uri.parse(file['url']));
      if (response.statusCode != 200) {
        throw HttpException('error ${response.statusCode}');
      }
      final directory = await getTemporaryDirectory();
      final local = File(p.join(
          directory.path, '${file['public_id']}.${file['format']}'));
      await local.writeAsBytes(response.bodyBytes);
      final result = await OpenFilex.open(local.path);
      if (result.type != ResultType.done) problem = result.message;
    } catch (e) {
      debugPrint('Could not open document: $e');
      problem = 'Could not open ${file['filename']}.';
    }
    if (problem != null && mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(problem)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final List<Map<String, dynamic>> images = widget.files
        .where((file) => file['type'] == 'image' && file['filePath'] != null)
        .toList();
    final List<Map<String, dynamic>> documents = widget.files
        .where((file) => file['type'] == 'file' && file['filePath'] != null)
        .toList();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Gallery & Files'),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => Navigator.pop(context),
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(12),
        child: ListView(
          children: [
            if (isLoading) const LinearProgressIndicator(),
            if (error != null)
              Padding(
                padding: const EdgeInsets.all(12),
                child: Text(error!, style: const TextStyle(color: Colors.red)),
              ),
            _buildSection(
              title: "Saved Images",
              items: savedImages,
              isImage: true,
              isSaved: true,
            ),
            _buildSection(
              title: "Saved Documents",
              items: savedDocuments,
              isImage: false,
              isSaved: true,
            ),
            _buildSection(
              title: "Images in This Chat",
              items: images,
              isImage: true,
              isSaved: false,
            ),
            _buildSection(
              title: "Files in This Chat",
              items: documents,
              isImage: false,
              isSaved: false,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSection({
    required String title,
    required List<dynamic> items,
    required bool isImage,
    required bool isSaved,
  }) {
    return ExpansionTile(
      initiallyExpanded: true,
      title: Text(
        title,
        style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
      ),
      children: items.isNotEmpty
          ? [
              GridView.builder(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 3,
                  crossAxisSpacing: 8,
                  mainAxisSpacing: 8,
                ),
                itemCount: items.length,
                itemBuilder: (context, index) {
                  return isSaved
                      ? (isImage
                          ? _buildSavedImage(items[index])
                          : _buildSavedDocument(items[index]))
                      : _buildFileItem(items[index], isImage: isImage);
                },
              ),
            ]
          : [
              Padding(
                padding: const EdgeInsets.all(12),
                child: Text(
                  "No ${isImage ? 'images' : 'files'} available.",
                  style: const TextStyle(color: Colors.grey),
                ),
              )
            ],
    );
  }

  Widget _buildSavedImage(String imageUrl) {
    return GestureDetector(
      onTap: () {
        // Optionally allow users to open image in full screen
        showDialog(
          context: context,
          builder: (context) => Dialog(
            child: Image.network(imageUrl),
          ),
        );
      },
      child: ClipRRect(
        borderRadius: BorderRadius.circular(8),
        child: Image.network(
          imageUrl,
          fit: BoxFit.cover,
          loadingBuilder: (context, child, loadingProgress) {
            if (loadingProgress == null) return child;
            return const Center(child: CircularProgressIndicator());
          },
          errorBuilder: (context, error, stackTrace) =>
              _imageErrorPlaceholder(),
        ),
      ),
    );
  }

  Widget _buildFileItem(Map<String, dynamic> file, {required bool isImage}) {
    final String? filePath = file['filePath'];

    return GestureDetector(
      onTap: () {
        if (filePath != null && filePath.isNotEmpty) {
          try {
            OpenFilex.open(filePath);
          } catch (e) {
            debugPrint("Error opening file: $e");
          }
        }
      },
      child: Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(8),
          color: Colors.grey.shade200,
        ),
        child: filePath != null && filePath.isNotEmpty
            ? isImage
                ? ClipRRect(
                    borderRadius: BorderRadius.circular(8),
                    child: Image.file(
                      File(filePath),
                      fit: BoxFit.cover,
                      errorBuilder: (context, error, stackTrace) =>
                          _imageErrorPlaceholder(),
                    ),
                  )
                : Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.insert_drive_file,
                          size: 40, color: Colors.grey),
                      const SizedBox(height: 4),
                      Text(
                        p.basename(filePath),
                        textAlign: TextAlign.center,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 12),
                      ),
                    ],
                  )
            : _fileErrorPlaceholder(isImage),
      ),
    );
  }

  Widget _buildSavedDocument(Map<String, dynamic> file) {
    return GestureDetector(
      onTap: () => _openDocument(file),
      child: Container(
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(8),
          color: Colors.grey.shade200,
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
                file['format'] == 'pdf'
                    ? Icons.picture_as_pdf
                    : Icons.description,
                size: 40,
                color: Colors.redAccent),
            const SizedBox(height: 4),
            Text(
              file['filename'] as String,
              textAlign: TextAlign.center,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(fontSize: 12),
            ),
          ],
        ),
      ),
    );
  }

  Widget _imageErrorPlaceholder() {
    return Container(
      alignment: Alignment.center,
      color: Colors.grey.shade300,
      child: const Icon(Icons.broken_image, size: 40, color: Colors.grey),
    );
  }

  Widget _fileErrorPlaceholder(bool isImage) {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Icon(
          isImage ? Icons.broken_image : Icons.error_outline,
          size: 40,
          color: Colors.redAccent,
        ),
        const SizedBox(height: 4),
        const Text(
          "File not found",
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 12, color: Colors.redAccent),
        ),
      ],
    );
  }
}
