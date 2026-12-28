import 'package:flutter/cupertino.dart';

import '../config.dart';
import '../conversation.dart';
import '../models.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'answer_text.dart';
import 'common.dart';

/// A question and what came back: still loading, an error, photos or a written answer.
class ExchangeView extends StatelessWidget {
  final Exchange exchange;
  final VoidCallback onTryAgain;
  final void Function(Source) onOpenSource;
  final void Function(PhotoResult) onOpenPhoto;

  const ExchangeView({
    super.key,
    required this.exchange,
    required this.onTryAgain,
    required this.onOpenSource,
    required this.onOpenPhoto,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _buildQuestion(),
        const SizedBox(height: 16),
        _buildResult(),
      ],
    );
  }

  Widget _buildQuestion() {
    return Padding(
      padding: const EdgeInsets.only(left: 48),
      child: Align(
        alignment: Alignment.centerRight,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 9),
          decoration: const BoxDecoration(
            color: AppColors.question,
            borderRadius: BorderRadius.only(
              topLeft: Radius.circular(AppSizes.radiusCard),
              topRight: Radius.circular(AppSizes.radiusCard),
              bottomLeft: Radius.circular(AppSizes.radiusCard),
              bottomRight: Radius.circular(6),
            ),
          ),
          child: Text(exchange.question,
              style: AppText.forContent(AppText.body, exchange.question).copyWith(color: AppColors.questionText)),
        ),
      ),
    );
  }

  Widget _buildResult() {
    final error = exchange.error;
    final reply = exchange.reply;
    if (error != null) return ErrorCard(error: error, onTryAgain: onTryAgain);
    if (reply == null) return _buildLoading();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _buildOrigin(reply.usedMode),
        const SizedBox(height: 8),
        if (reply.photos.isNotEmpty)
          ..._buildPhotos(reply.photos)
        else if (reply.passagesOnly)
          ..._buildPassages(reply.sources)
        else
          ..._buildAnswer(reply),
        if (reply.numbersToCheck.isNotEmpty) ...[
          const SizedBox(height: 12),
          _buildNumberWarning(reply.numbersToCheck),
        ],
      ],
    );
  }

  Widget _buildLoading() {
    return const Row(
      children: [
        CupertinoActivityIndicator(),
        SizedBox(width: 10),
        Text('Looking for the answer...', style: AppText.support),
      ],
    );
  }

  /// Tells the user where the answer came from, which matters most in Auto mode.
  Widget _buildOrigin(AnswerMode usedMode) {
    final label = switch (usedMode) {
      AnswerMode.answers => 'From your documents',
      AnswerMode.photos => 'From your photos',
      _ => 'General answer, not from your files',
    };
    return Row(
      children: [
        Icon(usedMode.icon, size: 15, color: AppColors.inkSoft),
        const SizedBox(width: 6),
        Flexible(child: Text(label, style: AppText.caption.copyWith(fontWeight: FontWeight.w500))),
      ],
    );
  }

  List<Widget> _buildAnswer(BotReply reply) {
    return [
      AnswerText(text: reply.text, sources: reply.sources),
      if (reply.sources.isNotEmpty) ...[
        const SizedBox(height: 12),
        GroupedList(rows: [for (final source in reply.sources) _buildSource(source)]),
      ],
    ];
  }

  /// A wrong digit looks just as good as a right one, so say when the photo was hard to read.
  Widget _buildNumberWarning(List<String> numbers) {
    return NoteBox.warning(
      title: numbers.length == 1 ? 'Please check this number' : 'Please check these numbers',
      text: '${numbers.join(', ')}\nThe photo was hard to read here. Compare with your document before you use it.',
    );
  }

  Widget _buildSource(Source source) {
    return CupertinoButton(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      onPressed: () => onOpenSource(source),
      child: Row(
        children: [
          DocumentThumbnail(url: source.url, isImage: source.isImage),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(source.filename,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: AppText.support.copyWith(color: AppColors.ink, fontWeight: FontWeight.w600)),
                Text('Page ${source.page}', style: AppText.caption),
              ],
            ),
          ),
          const SizedBox(width: 8),
          NumberBadge(source.number),
          const SizedBox(width: 10),
          chevron,
        ],
      ),
    );
  }

  /// Shown when the backend has no Groq key: it can search but not write.
  List<Widget> _buildPassages(List<Source> sources) {
    return [
      const Text('I can’t write an answer without the Groq key. These are the closest passages:',
          style: AppText.body),
      const SizedBox(height: 12),
      GroupedList(rows: [for (final source in sources) _buildPassage(source)]),
    ];
  }

  Widget _buildPassage(Source source) {
    return CupertinoButton(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      onPressed: () => onOpenSource(source),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    NumberBadge(source.number),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text('${source.filename}, page ${source.page}',
                          maxLines: 1, overflow: TextOverflow.ellipsis, style: AppText.caption),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                Text(source.snippet,
                    maxLines: 4,
                    overflow: TextOverflow.ellipsis,
                    style: AppText.forContent(AppText.support, source.snippet).copyWith(color: AppColors.ink)),
              ],
            ),
          ),
          const SizedBox(width: 8),
          chevron,
        ],
      ),
    );
  }

  /// The best match is large, the others are next to each other below it.
  List<Widget> _buildPhotos(List<PhotoResult> photos) {
    return [
      const Text('The closest photos, best match first.', style: AppText.body),
      const SizedBox(height: 12),
      _buildPhoto(photos.first, 220),
      if (photos.length > 1) ...[
        const SizedBox(height: 12),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            for (final (index, photo) in photos.skip(1).indexed) ...[
              if (index > 0) const SizedBox(width: 12),
              Expanded(child: _buildPhoto(photo, 106)),
            ],
          ],
        ),
      ],
    ];
  }

  Widget _buildPhoto(PhotoResult photo, double height) {
    return CupertinoButton(
      padding: EdgeInsets.zero,
      onPressed: () => onOpenPhoto(photo),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          RemotePhoto(photo.url, width: double.infinity, height: height),
          const SizedBox(height: 6),
          Text(photo.filename,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: AppText.support.copyWith(color: AppColors.ink, fontWeight: FontWeight.w500)),
        ],
      ),
    );
  }
}

/// Explains what went wrong with a question, and offers to try again.
class ErrorCard extends StatelessWidget {
  final ApiException error;
  final VoidCallback onTryAgain;
  const ErrorCard({super.key, required this.error, required this.onTryAgain});

  @override
  Widget build(BuildContext context) {
    final (icon, title, text) = switch (error.problem) {
      ApiProblem.offline => (
          CupertinoIcons.wifi_exclamationmark,
          'Can’t reach your server',
          'There was no reply from $apiBaseUrl. ${error.message}'
        ),
      ApiProblem.missingKey => (CupertinoIcons.lock, 'Chat needs a key', error.message),
      ApiProblem.refused => (CupertinoIcons.exclamationmark_triangle, 'That didn’t work', error.message),
    };
    final isKey = error.problem == ApiProblem.missingKey;
    return AppCard(
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              IconTile(icon,
                  color: isKey ? AppColors.amber : AppColors.red,
                  background: isKey ? AppColors.amberTint : AppColors.redTint),
              const SizedBox(width: 12),
              Expanded(child: Text(title, style: AppText.headline)),
            ],
          ),
          const SizedBox(height: 12),
          Text(text, style: AppText.bodySoft),
          const SizedBox(height: 14),
          AppButton(label: 'Try again', look: isKey ? ButtonLook.quiet : ButtonLook.main, onPressed: onTryAgain),
        ],
      ),
    );
  }
}
