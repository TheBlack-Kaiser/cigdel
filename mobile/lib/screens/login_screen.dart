import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/api_service.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final phoneCtrl = TextEditingController();
  final nameCtrl = TextEditingController();
  final otpCtrl = TextEditingController();
  bool otpSent = false;
  String? message;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Cigerrate Login')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          children: [
            const Text('Hostel Cigarette Delivery', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
            const SizedBox(height: 24),
            if (!otpSent) ...[
              TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Name')),
              const SizedBox(height: 12),
              TextField(controller: phoneCtrl, decoration: const InputDecoration(labelText: 'Phone'), keyboardType: TextInputType.phone),
              const SizedBox(height: 20),
              ElevatedButton(
                onPressed: () async {
                  final api = context.read<ApiService>();
                  final ok = await api.sendOtp(phoneCtrl.text, nameCtrl.text);
                  if (ok) setState(() => otpSent = true);
                  else setState(() => message = 'Failed to send OTP');
                },
                child: const Text('Send OTP'),
              ),
            ] else ...[
              TextField(controller: otpCtrl, decoration: const InputDecoration(labelText: 'Enter OTP'), keyboardType: TextInputType.number),
              const SizedBox(height: 16),
              ElevatedButton(
                onPressed: () async {
                  final api = context.read<ApiService>();
                  final ok = await api.verifyOtp(phoneCtrl.text, otpCtrl.text);
                  if (ok) {
                    // navigate to catalog
                  } else {
                    setState(() => message = 'Invalid OTP');
                  }
                },
                child: const Text('Verify OTP'),
              ),
            ],
            if (message != null) ...[
              const SizedBox(height: 16),
              Text(message!, style: const TextStyle(color: Colors.red)),
            ],
          ],
        ),
      ),
    );
  }
}
