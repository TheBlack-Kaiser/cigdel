import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'services/api_service.dart';
import 'screens/login_screen.dart';

void main() {
  runApp(const ChocolateDeliveryApp());
}

class ChocolateDeliveryApp extends StatelessWidget {
  const ChocolateDeliveryApp({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider(
      create: (_) => ApiService(),
      child: MaterialApp(
        title: 'Chocolate Delivery',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
            useMaterial3: true, colorSchemeSeed: const Color(0xFF1a1a1a)),
        home: const LoginScreen(),
      ),
    );
  }
}
