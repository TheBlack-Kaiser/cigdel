import 'package:flutter/material.dart';
import 'package:firebase_auth/firebase_auth.dart' as firebase_auth;
import 'package:provider/provider.dart';

import '../services/api_service.dart';
import '../services/firebase_sync_service.dart';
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
  bool _finishingLogin = false;
  String? _verificationId;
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
      await FirebaseSyncService.initializeForPhoneAuth();
      await firebase_auth.FirebaseAuth.instance.verifyPhoneNumber(
        phoneNumber: _phoneNumber,
        timeout: const Duration(seconds: 60),
        verificationCompleted: _completeWithCredential,
        verificationFailed: (error) {
          if (!mounted) return;
          setState(() {
            busy = false;
            message = _phoneAuthError(error);
          });
        },
        codeSent: (verificationId, _) {
          if (!mounted) return;
          setState(() {
            _verificationId = verificationId;
            otpSent = true;
            busy = _finishingLogin;
          });
        },
        codeAutoRetrievalTimeout: (verificationId) {
          _verificationId = verificationId;
        },
      );
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          message = error.message;
          busy = false;
        });
      }
    } on firebase_auth.FirebaseAuthException catch (error) {
      if (mounted) {
        setState(() {
          message = _phoneAuthError(error);
          busy = false;
        });
      }
    }
  }

  Future<void> _verifyOtp() async {
    final verificationId = _verificationId;
    if (verificationId == null) {
      setState(() => message = 'Request a new verification code.');
      return;
    }
    final credential = firebase_auth.PhoneAuthProvider.credential(
      verificationId: verificationId,
      smsCode: otpCtrl.text.trim(),
    );
    await _completeWithCredential(credential);
  }

  Future<void> _completeWithCredential(
    firebase_auth.PhoneAuthCredential credential,
  ) async {
    if (_finishingLogin) return;
    _finishingLogin = true;
    if (mounted) {
      setState(() {
        busy = true;
        message = null;
      });
    }
    try {
      await firebase_auth.FirebaseAuth.instance
          .signInWithCredential(credential);
      await _finishLogin();
    } on firebase_auth.FirebaseAuthException catch (error) {
      if (mounted) setState(() => message = _phoneAuthError(error));
    } on ApiException catch (error) {
      await firebase_auth.FirebaseAuth.instance.signOut();
      if (mounted) setState(() => message = error.message);
    } finally {
      _finishingLogin = false;
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _finishLogin() async {
    final api = context.read<ApiService>();
    final firebaseUser = firebase_auth.FirebaseAuth.instance.currentUser;
    final idToken = await firebaseUser?.getIdToken();
    if (idToken == null) {
      throw const ApiException('Firebase could not verify this phone number.');
    }
    final user = await api.firebaseLogin(idToken, nameCtrl.text.trim());
    if (!mounted) return;
    final Widget destination;
    if (user.role == 'admin') {
      destination = const AdminHomeScreen();
    } else if (user.role == 'customer') {
      destination = const CustomerHomeScreen();
    } else {
      await api.logout();
      await firebase_auth.FirebaseAuth.instance.signOut();
      setState(() => message = 'This account is no longer supported.');
      return;
    }
    Navigator.of(context).pushReplacement(
      MaterialPageRoute<void>(builder: (_) => destination),
    );
  }

  String _phoneAuthError(firebase_auth.FirebaseAuthException error) {
    return switch (error.code) {
      'invalid-phone-number' => 'Enter a valid phone number.',
      'too-many-requests' => 'Too many attempts. Please try again later.',
      'quota-exceeded' => 'SMS limit reached. Please try again later.',
      'operation-not-allowed' =>
        'Phone sign-in is not enabled for this Firebase project.',
      'invalid-verification-code' => 'That verification code is incorrect.',
      'session-expired' => 'That code has expired. Request a new one.',
      _ => error.message ?? 'Phone verification failed. Please try again.',
    };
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
              onPressed: busy
                  ? null
                  : () => setState(() {
                        otpSent = false;
                        _verificationId = null;
                        otpCtrl.clear();
                      }),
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
