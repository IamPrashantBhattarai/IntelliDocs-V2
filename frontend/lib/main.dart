import 'dart:io';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:file_picker/file_picker.dart';
import 'package:path/path.dart';
import 'package:open_filex/open_filex.dart';
import 'screens/gallery_screen.dart';
import 'services/api_service.dart';

void main() {
  runApp(ChatApp());
}

class ChatApp extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'IntelliDocs',
      theme: ThemeData(
        primaryColor: Color(0xFF10A37F),
        scaffoldBackgroundColor: Colors.white,
        fontFamily: 'Inter',
      ),
      home: ChatScreen(), // Add this line
    );
  }
}

class ChatScreen extends StatefulWidget {
  @override
  _ChatScreenState createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final TextEditingController _controller = TextEditingController();
  final List<Map<String, dynamic>> _messages = [];
  final FocusNode _focusNode = FocusNode();
  final ApiService _api = const ApiService();

  int key = 0; //🔑 State variable for tracking mode

  void _setMode(int newKey) {
    setState(() {
      key = newKey; // Updates the mode based on button pressed
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  /// Shows [question]'s progress and then the reply, or the error if it fails.
  Future<void> _showReply(String progress, Future<BotReply> question) async {
    final loading = {'type': 'text', 'content': progress, 'sender': 'bot'};
    setState(() => _messages.add(loading));
    BotReply reply;
    try {
      reply = await question;
    } on ApiException catch (e) {
      reply = BotReply(text: '⚠️ ${e.message}');
    } catch (e) {
      debugPrint('Unexpected error: $e');
      reply = const BotReply(text: '⚠️ Something went wrong.');
    }
    if (!mounted) return; // the screen was closed while waiting
    setState(() {
      _messages.remove(loading);
      if (reply.text != null) {
        _messages.add({'type': 'text', 'content': reply.text, 'sender': 'bot'});
      }
      for (final url in reply.images) {
        _messages.add({'type': 'image', 'filePath': url, 'sender': 'bot'});
      }
    });
  }

  Future<void> _addImage() async {
    final picker = ImagePicker();
    final XFile? pickedFile =
        await picker.pickImage(source: ImageSource.gallery);
    if (pickedFile != null) _handleFile(File(pickedFile.path), isImage: true);
  }

  Future<void> _takePhoto() async {
    final picker = ImagePicker();
    final XFile? pickedFile =
        await picker.pickImage(source: ImageSource.camera);

    if (pickedFile != null) _handleFile(File(pickedFile.path), isImage: true);
  }

  Future<void> _addFile() async {
    FilePickerResult? result = await FilePicker.platform.pickFiles();
    if (result != null && result.files.single.path != null) {
      _handleFile(File(result.files.single.path!));
    }
  }

  Future<void> _handleFile(File file, {bool isImage = false}) async {
    if (!mounted) return;
    setState(() {
      _messages.add({
        'type': isImage ? 'image' : 'file',
        'filePath': file.path,
        'sender': 'user'
      });
    });
    await _showReply('⏳ Uploading and reading...',
        _api.uploadFile(file).then((message) => BotReply(text: message)));
  }

  Future<void> _sendMessage() async {
    final userMessage = _controller.text.trim();
    if (userMessage.isEmpty) return;

    setState(() {
      _messages.add({'type': 'text', 'content': userMessage, 'sender': 'user'});
      _controller.clear();
    });
    await _showReply('🤔 Thinking...', _api.ask(userMessage, key));
  }

  void _openFile(String filePath) => OpenFilex.open(filePath);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title:
            Text('IntelliDocs', style: TextStyle(fontWeight: FontWeight.w600)),
        centerTitle: false,
        elevation: 2,
        shadowColor: Colors.black12,
        actions: [
          Padding(
            padding: const EdgeInsets.all(8.0),
            child: ClipOval(
              child: Material(
                color: Colors.transparent, // Transparent background
                child: InkWell(
                  splashColor: Colors.grey.withOpacity(0.2), // Button effect
                  onTap: () {
                    Navigator.push(
                      context,
                      MaterialPageRoute(
                        builder: (context) => GalleryScreen(files: _messages),
                      ),
                    );
                  },
                  child: Ink.image(
                    image: AssetImage('assets/logo/app_logo.jpg'),
                    width: 40,
                    height: 40,
                    fit: BoxFit.cover,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
      body: Column(
        children: [
          Expanded(
            child: ListView.builder(
              padding: EdgeInsets.all(16),
              itemCount: _messages.length,
              itemBuilder: (context, index) {
                final message = _messages[index];
                final isUser = message['sender'] == 'user';

                return Container(
                  margin: EdgeInsets.only(bottom: 12),
                  child: Row(
                    mainAxisAlignment: isUser
                        ? MainAxisAlignment.end
                        : MainAxisAlignment.start,
                    children: [
                      if (!isUser) ...[
                        Padding(
                          padding: const EdgeInsets.only(right: 8.0),
                          child: CircleAvatar(
                            backgroundColor: Colors.transparent,
                            backgroundImage:
                                AssetImage('assets/logo/app_logo.jpg'),
                            radius: 20, // Adjust size as needed
                          ),
                        ),
                        SizedBox(width: 8),
                      ],
                      ConstrainedBox(
                        constraints: BoxConstraints(
                            maxWidth: MediaQuery.of(context).size.width * 0.75),
                        child: Container(
                          padding: EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color:
                                isUser ? Color(0xFF10A37F) : Color(0xFFF7F7F8),
                            borderRadius: BorderRadius.only(
                              topLeft: Radius.circular(12),
                              topRight: Radius.circular(12),
                              bottomLeft: isUser
                                  ? Radius.circular(12)
                                  : Radius.circular(4),
                              bottomRight: isUser
                                  ? Radius.circular(4)
                                  : Radius.circular(12),
                            ),
                          ),
                          child: _buildMessageContent(message, isUser: isUser),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          ),
          _buildActionButtons(),
          _buildInputArea(),
        ],
      ),
    );
  }

  Widget _buildMessageContent(Map<String, dynamic> message,
      {required bool isUser}) {
    if (message['type'] == 'text') {
      return Text(
        message['content'],
        style: TextStyle(
            color: isUser ? Colors.white : Colors.black, fontSize: 16),
      );
    }

    if (message['type'] == 'image') {
      final filePath = message['filePath'];
      final isNetworkImage = filePath.startsWith('http');
      return ClipRRect(
        borderRadius: BorderRadius.circular(8),
        child: isNetworkImage
            ? Image.network(
                filePath,
                height: 200,
                width: 200,
                fit: BoxFit.cover,
                errorBuilder: (context, error, stackTrace) {
                  return Text("Error loading image");
                },
              )
            : Image.file(
                File(filePath),
                height: 200,
                width: 200,
                fit: BoxFit.cover,
              ),
      );
    }

    return InkWell(
      onTap: () => _openFile(message['filePath']),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.insert_drive_file,
              color: isUser ? Colors.white70 : Colors.grey),
          SizedBox(width: 8),
          Text(basename(message['filePath'])),
        ],
      ),
    );
  }

  Widget _buildActionButtons() {
    return Padding(
      padding: EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceEvenly,
        children: [
          _buildActionButton(Icons.home, "Automode", 0, Colors.blueAccent),
          _buildActionButton(
              Icons.description, "Text_Extract", 1, Colors.redAccent),
          _buildActionButton(
              Icons.photo_library, "Image_Retriev", 2, Colors.greenAccent),
          _buildActionButton(
              Icons.personal_injury_rounded, "Freewill", 3, Colors.grey),
        ],
      ),
    );
  }

  /// Builds a single action button with shadow effect when selected
  Widget _buildActionButton(
      IconData icon, String label, int mode, Color activeColor) {
    bool isActive = key == mode; // Check if this button is active

    return Column(
      children: [
        Container(
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            boxShadow: isActive
                ? [
                    BoxShadow(
                      color: activeColor.withOpacity(0.5), // Glowing effect
                      spreadRadius: 4,
                      blurRadius: 8,
                      offset: Offset(
                          0, 2), // Adjusted for a slight elevation effect
                    )
                  ]
                : [], // No shadow when inactive
          ),
          child: IconButton(
            icon: Icon(icon, color: isActive ? activeColor : Colors.grey),
            onPressed: () {
              _setMode(mode);
            },
          ),
        ),
        Text(label,
            style: TextStyle(
                fontSize: 12, color: isActive ? activeColor : Colors.grey)),
      ],
    );
  }

  Widget _buildInputArea() {
    return Container(
      padding: EdgeInsets.all(16),
      decoration: BoxDecoration(
        border: Border(top: BorderSide(color: Colors.grey.shade200)),
      ),
      child: Row(
        children: [
          PopupMenuButton<String>(
            icon: Icon(Icons.add, color: Color(0xFF10A37F)),
            itemBuilder: (context) => [
              PopupMenuItem(value: 'photo', child: Text('Photo Library')),
              PopupMenuItem(value: 'camera', child: Text('Take Photo')),
              PopupMenuItem(value: 'file', child: Text('Upload File')),
            ],
            onSelected: (value) {
              if (value == 'photo') _addImage();
              if (value == 'camera') _takePhoto();
              if (value == 'file') _addFile();
            },
          ),
          Expanded(
            child: TextField(
              controller: _controller,
              focusNode: _focusNode,
              decoration: InputDecoration(
                hintText: 'Message...',
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(24),
                  borderSide: BorderSide.none,
                ),
                filled: true,
                fillColor: Colors.grey.shade100,
                contentPadding:
                    EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              ),
              onSubmitted: (_) => _sendMessage(),
            ),
          ),
          SizedBox(width: 8),
          Container(
            decoration: BoxDecoration(
              color: Color(0xFF10A37F),
              shape: BoxShape.circle,
            ),
            child: IconButton(
              icon: Icon(Icons.send, color: Colors.white),
              onPressed: _sendMessage,
            ),
          ),
        ],
      ),
    );
  }
}
