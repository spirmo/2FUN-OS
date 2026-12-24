import 'dart:convert';
import 'package:flutter/material.dart';

class ConceptReviewPage extends StatelessWidget {
  final int approvalId;
  final Map<String, dynamic> submission;

  const ConceptReviewPage({
    super.key,
    required this.approvalId,
    required this.submission,
  });

  dynamic _decodePayload() {
    final raw = submission["payload"];

    if (raw is Map) {
      return raw;
    }

    if (raw is String && raw.isNotEmpty) {
      try {
        return jsonDecode(raw);
      } catch (_) {
        return null;
      }
    }

    return null;
  }

  String _displayValue(dynamic value) {
    if (value == null) return "-";
    if (value is String) return value;
    if (value is num || value is bool) return value.toString();

    try {
      return const JsonEncoder.withIndent("  ").convert(value);
    } catch (_) {
      return value.toString();
    }
  }

  @override
  Widget build(BuildContext context) {
    final payload = _decodePayload();
    final dynamic rawItems =
        payload is Map ? payload["items"] : null;

    final List<MapEntry<String, dynamic>> entries = [];

    if (rawItems is Map) {
      for (final entry in rawItems.entries) {
        entries.add(
          MapEntry(entry.key.toString(), entry.value),
        );
      }
    } else if (rawItems is List) {
      for (var i = 0; i < rawItems.length; i++) {
        final item = rawItems[i];
        if (item is Map) {
          entries.add(
            MapEntry(
              (item["item_key"] ?? "item_${i + 1}").toString(),
              item["item_value"] ?? item["value"] ?? item,
            ),
          );
        } else {
          entries.add(MapEntry("item_${i + 1}", item));
        }
      }
    }

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        title: Text("Approval #$approvalId"),
        backgroundColor: Colors.black,
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  "Concept: ${submission["concept_code"] ?? "-"}",
                  style: const TextStyle(color: Colors.white),
                ),
                Text(
                  "Version: ${submission["version"] ?? "-"}",
                  style: const TextStyle(color: Colors.white70),
                ),
                Text(
                  "Submitted items: ${entries.length}",
                  style: const TextStyle(color: Colors.amber),
                ),
              ],
            ),
          ),
          const Divider(color: Colors.white24),
          Expanded(
            child: entries.isEmpty
                ? const Center(
                    child: Text(
                      "No items found in server payload",
                      style: TextStyle(color: Colors.white),
                    ),
                  )
                : ListView.builder(
                    padding: const EdgeInsets.all(12),
                    itemCount: entries.length,
                    itemBuilder: (context, index) {
                      final entry = entries[index];
                      return Card(
                        color: Colors.grey[900],
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment:
                                CrossAxisAlignment.start,
                            children: [
                              Text(
                                entry.key,
                                style: const TextStyle(
                                  color: Colors.amber,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const SizedBox(height: 8),
                              SelectableText(
                                _displayValue(entry.value),
                                style: const TextStyle(
                                  color: Colors.white,
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
          ),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            color: Colors.grey[900],
            child: const Text(
              "Review decisions are disabled until trusted "
              "reviewer authority is activated.",
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.orange),
            ),
          ),
        ],
      ),
    );
  }
}
