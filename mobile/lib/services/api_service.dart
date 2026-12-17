import 'dart:io';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../models/user.dart';

const String baseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'https://cigdel-3.onrender.com',
);

class ApiException implements Exception {
  final String message;

  const ApiException(this.message);

  @override
  String toString() => message;
}

class ApiService extends ChangeNotifier {
  String? token;
  String? firebaseCustomToken;
  User? user;

  Map<String, String> _headers({bool json = true}) {
    final headers = <String, String>{};
    if (json) headers['Content-Type'] = 'application/json';
    if (token != null) headers['Authorization'] = 'Bearer $token';
    return headers;
  }

  Future<http.Response> _send(Future<http.Response> Function() request) async {
    try {
      return await request();
    } on SocketException catch (error) {
      throw ApiException('Network error: ${error.message}');
    } on HttpException catch (error) {
      throw ApiException('Network error: ${error.message}');
    } on http.ClientException catch (error) {
      throw ApiException('Network error: ${error.message}');
    }
  }

  dynamic _decode(String body) {
    try {
      return jsonDecode(body);
    } on FormatException {
      throw const ApiException('The server returned an invalid response.');
    }
  }

  void _requireSuccess(http.Response response) {
    if (response.statusCode >= 200 && response.statusCode < 300) return;
    var message = 'Request failed (${response.statusCode})';
    try {
      final body = _decode(response.body);
      if (body is Map && body['detail'] is String) {
        message = body['detail'] as String;
      }
    } on ApiException {
      if (response.body.isNotEmpty) message = response.body;
    }
    throw ApiException(message);
  }

  Future<void> sendOtp(String phone, String name) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/users/send-otp'),
          headers: _headers(),
          body: jsonEncode({'phone': phone, 'name': name}),
        ));
    _requireSuccess(response);
  }

  Future<User> verifyOtp(String phone, String otp) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/users/verify-otp'),
          headers: _headers(),
          body: jsonEncode({'phone': phone, 'otp': otp}),
        ));
    _requireSuccess(response);
    final body = _decode(response.body) as Map<String, dynamic>;
    token = body['access_token'] as String;
    firebaseCustomToken = body['firebase_custom_token'] as String?;
    user = User.fromJson(body['user'] as Map<String, dynamic>);
    notifyListeners();
    return user!;
  }

  Future<List<Product>> getProducts() async {
    final response = await _send(() => http.get(
          Uri.parse('$baseUrl/api/products'),
          headers: _headers(json: false),
        ));
    _requireSuccess(response);
    final list = _decode(response.body) as List;
    return list
        .map((item) => Product.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<Product> createProduct({
    required String brand,
    required String type,
    required int priceCents,
    required int stockQty,
  }) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/products'),
          headers: _headers(),
          body: jsonEncode({
            'brand': brand,
            'type': type,
            'price_cents': priceCents,
            'stock_qty': stockQty,
          }),
        ));
    _requireSuccess(response);
    return Product.fromJson(_decode(response.body) as Map<String, dynamic>);
  }

  Future<Product> updateProduct(
      int productId, Map<String, dynamic> changes) async {
    final response = await _send(() => http.patch(
          Uri.parse('$baseUrl/api/products/$productId'),
          headers: _headers(),
          body: jsonEncode(changes),
        ));
    _requireSuccess(response);
    return Product.fromJson(_decode(response.body) as Map<String, dynamic>);
  }

  Future<void> deleteProduct(int productId) async {
    final response = await _send(() => http.delete(
          Uri.parse('$baseUrl/api/products/$productId'),
          headers: _headers(json: false),
        ));
    _requireSuccess(response);
  }

  Future<void> uploadProductImage({
    required int productId,
    required String filePath,
  }) async {
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/products/$productId/image'),
    );
    if (token != null) request.headers['Authorization'] = 'Bearer $token';
    request.files.add(await http.MultipartFile.fromPath('image', filePath));
    http.Response response;
    try {
      response = await http.Response.fromStream(await request.send());
    } on SocketException catch (error) {
      throw ApiException('Network error: ${error.message}');
    } on HttpException catch (error) {
      throw ApiException('Network error: ${error.message}');
    } on http.ClientException catch (error) {
      throw ApiException('Network error: ${error.message}');
    }
    _requireSuccess(response);
  }

  Future<Order> createOrder({
    required String deliveryAddress,
    required String paymentMode,
    required List<Map<String, dynamic>> items,
  }) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/orders'),
          headers: _headers(),
          body: jsonEncode({
            'delivery_address': deliveryAddress,
            'payment_mode': paymentMode,
            'items': items,
          }),
        ));
    _requireSuccess(response);
    return Order.fromJson(_decode(response.body) as Map<String, dynamic>);
  }

  Future<List<Order>> getOrders() async {
    final response = await _send(() => http.get(
          Uri.parse('$baseUrl/api/orders'),
          headers: _headers(json: false),
        ));
    _requireSuccess(response);
    final list = _decode(response.body) as List;
    return list
        .map((item) => Order.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<List<Order>> getAdminOrders() async {
    final response = await _send(() => http.get(
          Uri.parse('$baseUrl/api/admin/orders'),
          headers: _headers(json: false),
        ));
    _requireSuccess(response);
    final list = _decode(response.body) as List;
    return list
        .map((item) => Order.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<void> startAdminDelivery(int orderId) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/admin/orders/$orderId/delivery-otp'),
          headers: _headers(),
        ));
    _requireSuccess(response);
  }

  Future<Order> completeAdminDelivery({
    required int orderId,
    required String otp,
  }) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/admin/orders/$orderId/complete'),
          headers: _headers(),
          body: jsonEncode({'otp': otp}),
        ));
    _requireSuccess(response);
    return Order.fromJson(_decode(response.body) as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> createPaymentQr(int orderId) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/payments/checkout/$orderId'),
          headers: _headers(),
        ));
    _requireSuccess(response);
    return _decode(response.body) as Map<String, dynamic>;
  }

  Future<void> registerDeviceToken(String deviceToken) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/notifications/device-token'),
          headers: _headers(),
          body: jsonEncode({
            'token': deviceToken,
            'platform':
                defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android',
          }),
        ));
    _requireSuccess(response);
  }

  Future<void> unregisterDeviceToken(String deviceToken) async {
    final response = await _send(() => http.delete(
          Uri.parse('$baseUrl/api/notifications/device-token')
              .replace(queryParameters: {'token': deviceToken}),
          headers: _headers(json: false),
        ));
    _requireSuccess(response);
  }

  Future<void> requestDeliveryOtp(int orderId) async {
    final response = await _send(() => http.post(
          Uri.parse('$baseUrl/api/delivery/orders/$orderId/delivery-otp'),
          headers: _headers(),
        ));
    _requireSuccess(response);
  }

  void logout() {
    token = null;
    firebaseCustomToken = null;
    user = null;
    notifyListeners();
  }
}
