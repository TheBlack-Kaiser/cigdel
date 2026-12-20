import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart' as firebase_auth;
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_database/firebase_database.dart';
import 'package:firebase_messaging/firebase_messaging.dart';

import '../models/user.dart';
import 'api_service.dart';

@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  if (Firebase.apps.isEmpty) {
    final options = _firebaseOptions();
    if (options != null) await Firebase.initializeApp(options: options);
  }
}

FirebaseOptions? _firebaseOptions() {
  const apiKey = String.fromEnvironment('FIREBASE_API_KEY');
  const appId = String.fromEnvironment('FIREBASE_APP_ID');
  const messagingSenderId =
      String.fromEnvironment('FIREBASE_MESSAGING_SENDER_ID');
  const projectId = String.fromEnvironment('FIREBASE_PROJECT_ID');
  const databaseURL = String.fromEnvironment('FIREBASE_DATABASE_URL');
  const storageBucket = String.fromEnvironment('FIREBASE_STORAGE_BUCKET');
  if (apiKey.isEmpty ||
      appId.isEmpty ||
      messagingSenderId.isEmpty ||
      projectId.isEmpty ||
      databaseURL.isEmpty) {
    return null;
  }
  return const FirebaseOptions(
    apiKey: apiKey,
    appId: appId,
    messagingSenderId: messagingSenderId,
    projectId: projectId,
    databaseURL: databaseURL,
    storageBucket: storageBucket,
  );
}

class FirebaseSyncService {
  static bool _initialized = false;
  static StreamSubscription<String>? _tokenRefreshSubscription;

  static Future<void> initializeForPhoneAuth() async {
    if (Firebase.apps.isNotEmpty) return;
    final options = _firebaseOptions();
    if (options == null) {
      throw const ApiException(
        'Firebase is not configured in this build. Add the Firebase app settings and rebuild.',
      );
    }
    await Firebase.initializeApp(options: options);
  }

  static Future<bool> initialize(ApiService api) async {
    final options = _firebaseOptions();
    final customToken = api.firebaseCustomToken;
    if (options == null) return false;
    if (Firebase.apps.isEmpty) {
      await Firebase.initializeApp(options: options);
    }
    final backendUid = api.user?.id.toString();
    final currentUid = firebase_auth.FirebaseAuth.instance.currentUser?.uid;
    if (customToken != null && currentUid != backendUid) {
      await firebase_auth.FirebaseAuth.instance
          .signInWithCustomToken(customToken);
    }
    if (firebase_auth.FirebaseAuth.instance.currentUser == null) return false;
    FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);
    await FirebaseMessaging.instance.requestPermission();
    final deviceToken = await FirebaseMessaging.instance.getToken();
    if (deviceToken != null) await api.registerDeviceToken(deviceToken);
    _tokenRefreshSubscription ??= FirebaseMessaging.instance.onTokenRefresh
        .listen(api.registerDeviceToken);
    _initialized = true;
    return true;
  }

  static Future<void> signOut(ApiService api) async {
    try {
      if (_initialized) {
        final deviceToken = await FirebaseMessaging.instance.getToken();
        if (deviceToken != null && api.token != null) {
          await api.unregisterDeviceToken(deviceToken);
        }
      }
    } finally {
      final subscription = _tokenRefreshSubscription;
      _tokenRefreshSubscription = null;
      if (subscription != null) await subscription.cancel();
      if (Firebase.apps.isNotEmpty) {
        await firebase_auth.FirebaseAuth.instance.signOut();
      }
      _initialized = false;
    }
  }

  static Stream<DatabaseEvent>? orderUpdates(User user) {
    if (!_initialized) return null;
    final path = switch (user.role) {
      'customer' => 'users/${user.id}/orders',
      _ => null,
    };
    if (path == null) return null;
    return FirebaseDatabase.instance.ref(path).onValue;
  }
}
