import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../services/api_service.dart';
import '../services/log.dart';
import '../theme.dart';
import '../widgets/common.dart';

/// Shown when the backend does not know this phone yet. Asks for the 6-digit code.
class PairScreen extends StatefulWidget {
  const PairScreen({super.key});

  @override
  State<PairScreen> createState() => _PairScreenState();
}

class _PairScreenState extends State<PairScreen> {
  static const _codeLength = 6;

  final _api = const ApiService();
  final _code = TextEditingController();
  bool _isSending = false;
  String? _error;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  /// When the code is right, the app replaces this screen with the home screen.
  Future<void> _connect() async {
    setState(() {
      _isSending = true;
      _error = null;
    });
    try {
      await _api.pair(_code.text);
    } on ApiException catch (e) {
      log('Pair', 'failed: ${e.problem.name}');
      if (!mounted) return;
      _code.clear();
      setState(() {
        _isSending = false;
        _error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final canConnect = !_isSending && _code.text.length == _codeLength;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(28, 72, 28, 24),
          children: [
            const Center(child: IconTile(CupertinoIcons.lock_shield, size: 88)),
            const SizedBox(height: 24),
            Semantics(
              header: true,
              child: const Text('Connect this phone', textAlign: TextAlign.center, style: AppText.sheetTitle),
            ),
            const SizedBox(height: 8),
            const Text(
              'Type the 6-digit code shown on your computer, where the backend is running.',
              textAlign: TextAlign.center,
              style: AppText.bodySoft,
            ),
            const SizedBox(height: 24),
            _buildCodeField(),
            if (_error != null) ...[
              const SizedBox(height: 14),
              NoteBox.error(title: 'Not connected', text: _error!),
            ],
            const SizedBox(height: 18),
            AppButton(
              label: _isSending ? 'Connecting…' : 'Connect',
              look: canConnect ? ButtonLook.main : ButtonLook.quiet,
              onPressed: canConnect ? _connect : null,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildCodeField() {
    return TextField(
      controller: _code,
      autofocus: true,
      enabled: !_isSending,
      keyboardType: TextInputType.number,
      inputFormatters: [
        FilteringTextInputFormatter.digitsOnly,
        LengthLimitingTextInputFormatter(_codeLength),
      ],
      textAlign: TextAlign.center,
      style: AppText.largeTitle.copyWith(letterSpacing: 8),
      decoration: InputDecoration(
        labelText: 'Pairing code',
        floatingLabelAlignment: FloatingLabelAlignment.center,
        filled: true,
        fillColor: AppColors.surface,
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppSizes.radiusButton)),
      ),
      onChanged: (_) => setState(() {}), // the button becomes active at 6 digits
    );
  }
}
