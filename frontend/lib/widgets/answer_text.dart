import 'package:flutter/material.dart';

import '../models.dart';
import '../theme.dart';
import 'common.dart';

/// Shows an answer from the language model:
///   [1] or 【1】 becomes a small green number, if there is a source with that number
///   **text**    becomes bold
class AnswerText extends StatelessWidget {
  final String text;
  final List<Source> sources;
  const AnswerText({super.key, required this.text, required this.sources});

  // Group 1 = bold text, group 2 = source numbers such as "1" or "1, 2"
  static final _special = RegExp(r'\*\*(.+?)\*\*|[\[【]\s*(\d+(?:\s*,\s*\d+)*)[^\]】]*[\]】]');

  @override
  Widget build(BuildContext context) {
    // SelectionArea lets the user copy a number or date from the answer.
    return SelectionArea(
      child: Text.rich(TextSpan(children: _buildSpans()), style: AppText.forContent(AppText.body, text)),
    );
  }

  List<InlineSpan> _buildSpans() {
    final spans = <InlineSpan>[];
    var position = 0;
    for (final match in _special.allMatches(text)) {
      spans.add(TextSpan(text: text.substring(position, match.start)));
      position = match.end;

      final bold = match.group(1);
      if (bold != null) {
        spans.add(TextSpan(text: bold, style: const TextStyle(fontWeight: FontWeight.w600)));
        continue;
      }
      final numbers = match.group(2)!.split(',').map((n) => int.parse(n.trim()));
      final known = numbers.where((n) => sources.any((s) => s.number == n));
      if (known.isEmpty) {
        spans.add(TextSpan(text: match.group(0))); // normal text in brackets, keep it
      }
      for (final number in known) {
        spans.add(WidgetSpan(
          alignment: PlaceholderAlignment.middle,
          child: Padding(padding: const EdgeInsets.symmetric(horizontal: 3), child: NumberBadge(number)),
        ));
      }
    }
    spans.add(TextSpan(text: text.substring(position)));
    return spans;
  }
}
