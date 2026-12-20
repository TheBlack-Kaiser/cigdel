import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'models/user.dart';
import 'services/api_service.dart';
import 'screens/admin_home_screen.dart';
import 'screens/customer_home_screen.dart';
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
        home: const _SessionGate(),
      ),
    );
  }
}

class _SessionGate extends StatefulWidget {
  const _SessionGate();

  @override
  State<_SessionGate> createState() => _SessionGateState();
}

class _SessionGateState extends State<_SessionGate> {
  late Future<bool> restoreFuture;

  @override
  void initState() {
    super.initState();
    restoreFuture = context.read<ApiService>().restoreSession();
  }

  @override
  Widget build(BuildContext context) {
    final api = context.watch<ApiService>();
    return FutureBuilder<bool>(
      future: restoreFuture,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return Scaffold(
            body: Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Text('Could not restore the saved login session.'),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: () => setState(
                        () => restoreFuture = api.restoreSession(),
                      ),
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            ),
          );
        }
        if (!snapshot.hasData) {
          return const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          );
        }
        if (!snapshot.data!) return const LoginScreen();

        final User? user = api.user;
        if (user?.role == 'admin') return const AdminHomeScreen();
        if (user?.role == 'customer') return const CustomerHomeScreen();
        return const LoginScreen();
      },
    );
  }
}
