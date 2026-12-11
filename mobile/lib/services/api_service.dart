import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:flutter/foundation.dart';
import '../models/user.dart';
import '../models/product.dart';
import '../models/order.dart';

const String baseUrl = 'http://10.0.2.2:8000'; // Android emulator; use your PC IP for physical device

class ApiService extends ChangeNotifier {
  String? token;
  User? user;

  Future<bool> sendOtp(String phone, String name) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/users/send-otp'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'phone': phone, 'name': name}),
    );
    return res.statusCode == 200;
  }

  Future<bool> verifyOtp(String phone, String otp) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/users/verify-otp?phone=$phone&otp=$otp'),
    );
    if (res.statusCode == 200) {
      user = User.fromJson(jsonDecode(res.body));
      notifyListeners();
      return true;
    }
    return false;
  }

  Future<List<Product>> getProducts() async {
    final res = await http.get(Uri.parse('$baseUrl/api/products'));
    if (res.statusCode == 200) {
      final list = jsonDecode(res.body) as List;
      return list.map((e) => Product.fromJson(e)).toList();
    }
    return [];
  }

  Future<Order?> createOrder({
    required String deliveryAddress,
    required String paymentMode,
    required List<Map<String, dynamic>> items,
  }) async {
    final res = await http.post(
      Uri.parse('$baseUrl/api/orders'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'delivery_address': deliveryAddress,
        'payment_mode': paymentMode,
        'items': items,
      }),
    );
    if (res.statusCode == 200) {
      return Order.fromJson(jsonDecode(res.body));
    }
    return null;
  }
}
