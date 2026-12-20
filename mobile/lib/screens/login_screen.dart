import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../services/api_service.dart';
import 'admin_home_screen.dart';
import 'customer_home_screen.dart';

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
  bool busy = false;
  String? message;

  @override
  void dispose() {
    phoneCtrl.dispose();
    nameCtrl.dispose();
    otpCtrl.dispose();
    super.dispose();
  }

  String get _phoneNumber => '+91${phoneCtrl.text.trim()}';

  Future<void> _sendOtp() async {
    if (!RegExp(r'^\d{10}$').hasMatch(phoneCtrl.text.trim())) {
      setState(() => message = 'Enter a 10-digit Indian mobile number.');
      return;
    }
    setState(() {
      busy = true;
      message = null;
    });
    try {
      await context
          .read<ApiService>()
          .sendOtp(_phoneNumber, nameCtrl.text.trim());
      if (mounted) setState(() => otpSent = true);
    } on ApiException catch (error) {
      if (mounted) setState(() => message = error.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _verifyOtp() async {
    setState(() {
      busy = true;
      message = null;
    });
    try {
      final api = context.read<ApiService>();
      final user = await api.verifyOtp(_phoneNumber, otpCtrl.text.trim());
      if (!mounted) return;
      final Widget destination;
      if (user.role == 'admin') {
        destination = const AdminHomeScreen();
      } else if (user.role == 'customer') {
        destination = const CustomerHomeScreen();
      } else {
        await api.logout();
        setState(() => message = 'This account is no longer supported.');
        return;
      }
      Navigator.of(context).pushReplacement(
        MaterialPageRoute<void>(builder: (_) => destination),
      );
    } on ApiException catch (error) {
      if (mounted) setState(() => message = error.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Chocolate Delivery Login')),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Text(
            'Chocolate Delivery',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 24),
          if (!otpSent) ...[
            TextField(
              controller: nameCtrl,
              decoration: const InputDecoration(labelText: 'Name'),
              textCapitalization: TextCapitalization.words,
            ),
            const SizedBox(height: 12),
            TextField(
              controller: phoneCtrl,
              decoration: const InputDecoration(
                labelText: 'Mobile number',
                prefixText: '+91 ',
              ),
              keyboardType: TextInputType.phone,
              maxLength: 10,
            ),
            const SizedBox(height: 20),
            FilledButton(
              onPressed: busy ? null : _sendOtp,
              child: Text(busy ? 'Sending...' : 'Send OTP'),
            ),
          ] else ...[
            Text('Enter the code sent to $_phoneNumber'),
            const SizedBox(height: 12),
            TextField(
              controller: otpCtrl,
              decoration: const InputDecoration(labelText: 'Enter OTP'),
              keyboardType: TextInputType.number,
              maxLength: 6,
            ),
            FilledButton(
              onPressed: busy ? null : _verifyOtp,
              child: Text(busy ? 'Verifying...' : 'Verify OTP'),
            ),
            TextButton(
              onPressed: busy ? null : () => setState(() => otpSent = false),
              child: const Text('Use a different phone number'),
            ),
          ],
          if (message != null) ...[
            const SizedBox(height: 16),
            Text(message!,
                style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ],
        ],
      ),
    );
  }
}
