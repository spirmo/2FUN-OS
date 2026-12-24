import 'dart:async';
import 'dart:io';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../../../core/config/app_config.dart';

class ConceptApiException implements Exception {
  final String message;

  const ConceptApiException(this.message);

  @override
  String toString() => message;
}

class ConceptApiService {
  Future<Map<String, dynamic>> submitConcept({
    required Map<String, dynamic> payload,
  }) async {
    late final http.Response response;

    try {
      response = await http
          .post(
            Uri.parse('$platformApiUrl/concepts/submit'),
            headers: {
              'Content-Type': 'application/json',
            },
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw const ConceptApiException(
        'زمان انتظار برای ارتباط با سرور به پایان رسید.',
      );
    } on SocketException {
      throw const ConceptApiException(
        'اتصال شبکه برقرار نیست. اینترنت و دسترسی به سرور را بررسی کنید.',
      );
    } on http.ClientException {
      throw const ConceptApiException(
        'ارتباط با سرور برقرار نشد. اتصال اینترنت را بررسی کنید.',
      );
    }

    dynamic decoded;

    try {
      decoded = jsonDecode(response.body);
    } on FormatException {
      throw const ConceptApiException(
        'پاسخ سرور قابل‌خواندن نیست.',
      );
    }

    if (decoded is! Map) {
      throw const ConceptApiException(
        'ساختار پاسخ سرور معتبر نیست.',
      );
    }

    final result = Map<String, dynamic>.from(decoded);

    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = result['reason'] ??
          result['error'] ??
          result['detail'] ??
          result['message'];

      throw ConceptApiException(
        detail?.toString() ??
            'خطای سرور (HTTP ${response.statusCode})',
      );
    }

    if (result['success'] != true) {
      final detail = result['reason'] ??
          result['error'] ??
          result['detail'] ??
          result['message'];

      throw ConceptApiException(
        detail?.toString() ?? 'ثبت Concept توسط سرور تأیید نشد.',
      );
    }

    final approvalId = int.tryParse(
      result['approval_id']?.toString() ?? '',
    );

    if (approvalId == null || approvalId <= 0) {
      throw const ConceptApiException(
        'پاسخ موفق سرور فاقد شناسه معتبر درخواست تأیید است.',
      );
    }

    return result;
  }


  Future<Map<String, dynamic>> submitCompletionRound({
    required String conceptCode,
    required String version,
    required Map<String, String> items,
    String? authorizationHeader,
  }) async {
    if (items.isEmpty) {
      throw const ConceptApiException('هیچ آیتمی برای ارسال وجود ندارد.');
    }

    final headers = <String, String>{
      'Content-Type': 'application/json',
    };
    if (authorizationHeader != null &&
        authorizationHeader.trim().isNotEmpty) {
      headers['Authorization'] = authorizationHeader.trim();
    }

    late final http.Response response;
    try {
      response = await http.post(
        Uri.parse('$platformApiUrl/concepts/$conceptCode/completion-rounds/submit'),
        headers: headers,
        body: jsonEncode({'version': version, 'items': items}),
      ).timeout(const Duration(seconds: 20));
    } on TimeoutException {
      throw const ConceptApiException('زمان ارتباط با سرور به پایان رسید.');
    } on SocketException {
      throw const ConceptApiException('اتصال شبکه برقرار نیست.');
    } on http.ClientException {
      throw const ConceptApiException('ارتباط با سرور برقرار نشد.');
    }

    dynamic decoded;
    try {
      decoded = jsonDecode(response.body);
    } on FormatException {
      throw const ConceptApiException('پاسخ سرور قابل‌خواندن نیست.');
    }
    if (decoded is! Map) {
      throw const ConceptApiException('ساختار پاسخ سرور معتبر نیست.');
    }

    final result = Map<String, dynamic>.from(decoded);
    final detail = result['detail'];
    final reason = detail is Map
        ? detail['reason']?.toString()
        : detail?.toString();

    if (response.statusCode == 401 || response.statusCode == 403) {
      throw ConceptApiException(
        reason ?? (response.statusCode == 401
            ? 'احراز هویت لازم است؛ توکن معتبر ارسال نشده است.'
            : 'اجازه ارسال این نوبت وجود ندارد.'),
      );
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ConceptApiException(
        reason ?? result['message']?.toString() ??
        'خطای سرور: HTTP ${response.statusCode}',
      );
    }
    if (result['success'] != true) {
      throw ConceptApiException(
        result['reason']?.toString() ??
        result['message']?.toString() ??
        'ثبت نوبت توسط سرور تأیید نشد.',
      );
    }

    final approvalId = int.tryParse(result['approval_id']?.toString() ?? '');
    final roundId = result['round_id']?.toString();
    if (approvalId == null || approvalId <= 0 ||
        roundId == null || roundId.isEmpty) {
      throw const ConceptApiException('شناسه نوبت معتبر نیست.');
    }
    return result;
  }

  Future<Map<String, dynamic>> getConcepts() async {
    final response = await http.get(
      Uri.parse('$platformApiUrl/concepts'),
    );

    return jsonDecode(response.body);
  }

  Future<Map<String, dynamic>> getConcept({
    required String conceptCode,
  }) async {
    final response = await http.get(
      Uri.parse('$platformApiUrl/concepts/$conceptCode?version=1.0'),
    );

    return jsonDecode(response.body);
  }
}
