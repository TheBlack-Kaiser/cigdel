import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_database/firebase_database.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../models/user.dart';
import '../services/api_service.dart';
import '../services/firebase_sync_service.dart';
import 'login_screen.dart';

class WorkerHomeScreen extends StatefulWidget {
  const WorkerHomeScreen({super.key});

  @override
  State<WorkerHomeScreen> createState() => _WorkerHomeScreenState();
}

class _WorkerHomeScreenState extends State<WorkerHomeScreen> {
  int tab = 0;
  bool loading = false;
  List<Order> orders = [];
  List<Order> history = [];
  int completedDeliveries = 0;
  int earningsCents = 0;
  Timer? clock;
  StreamSubscription<DatabaseEvent>? updatesSubscription;

  @override
  void initState() {
    super.initState();
    clock = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && tab == 0) setState(() {});
    });
    _refresh();
    _connectRealtime();
  }

  @override
  void dispose() {
    clock?.cancel();
    updatesSubscription?.cancel();
    super.dispose();
  }

  Future<void> _connectRealtime() async {
    try {
      final api = context.read<ApiService>();
      final user = api.user;
      if (user == null ||
          !await FirebaseSyncService.initialize(api) ||
          !mounted) return;
      updatesSubscription = FirebaseSyncService.orderUpdates(user)?.listen((_) {
        if (mounted) {
          if (tab == 0) {
            _refresh();
          } else {
            _loadHistory();
          }
        }
      });
    } on FirebaseException catch (error) {
      if (mounted) {
        _showMessage(
            'Live updates are unavailable: ${error.message ?? error.code}');
      }
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Live updates are unavailable: ${error.message}');
      }
    }
  }

  Future<void> _refresh() async {
    setState(() => loading = true);
    try {
      orders = await context.read<ApiService>().getDeliveryQueue();
      if (mounted) setState(() {});
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> _loadHistory() async {
    setState(() => loading = true);
    try {
      final api = context.read<ApiService>();
      final results = await Future.wait([
        api.getDeliveryHistory(),
        api.getDeliveryEarnings(),
      ]);
      if (!mounted) return;
      setState(() {
        history = results[0] as List<Order>;
        final totals = results[1] as Map<String, dynamic>;
        completedDeliveries = totals['completed_deliveries'] as int;
        earningsCents = totals['earnings_cents'] as int;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _accept(Order order) async {
    try {
      await context.read<ApiService>().acceptOrder(order.id);
      await _refresh();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  Future<void> _startDelivery(Order order) async {
    try {
      await context.read<ApiService>().startDelivery(order.id);
      await _refresh();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  Future<void> _complete(Order order) async {
    final result = await showDialog<({String otp, String photoPath})>(
      context: context,
      builder: (context) => const _DeliveryProofDialog(),
    );
    if (result == null || !mounted) return;
    try {
      final api = context.read<ApiService>();
      await api.uploadDeliveryProof(
        orderId: order.id,
        filePath: result.photoPath,
      );
      await api.completeDelivery(
        orderId: order.id,
        otp: result.otp,
      );
      _showMessage('Order #${order.id} delivered.');
      await _refresh();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  Future<void> _logout() async {
    final api = context.read<ApiService>();
    try {
      await FirebaseSyncService.signOut(api);
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Could not unregister push token: ${error.message}');
      }
    } on FirebaseException catch (error) {
      if (mounted) {
        _showMessage('Could not sign out of Firebase: ${error.message}');
      }
    } finally {
      api.logout();
    }
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute<void>(builder: (_) => const LoginScreen()),
      (_) => false,
    );
  }

  @override
  Widget build(BuildContext context) {
    final isQueue = tab == 0;
    return Scaffold(
      appBar: AppBar(
        title: Text(isQueue ? 'Worker queue' : 'Delivery history'),
        actions: [
          IconButton(
            onPressed: isQueue ? _refresh : _loadHistory,
            icon: const Icon(Icons.refresh),
          ),
          IconButton(onPressed: _logout, icon: const Icon(Icons.logout)),
        ],
      ),
      body: isQueue ? _queueBody() : _historyBody(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (index) {
          setState(() => tab = index);
          if (index == 1) _loadHistory();
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.delivery_dining),
            label: 'Queue',
          ),
          NavigationDestination(icon: Icon(Icons.history), label: 'History'),
        ],
      ),
    );
  }

  Widget _queueBody() {
    if (loading && orders.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (orders.isEmpty) {
      return Center(
        child: TextButton.icon(
          onPressed: _refresh,
          icon: const Icon(Icons.refresh),
          label: const Text('No queued orders. Refresh'),
        ),
      );
    }
    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView.builder(
        padding: const EdgeInsets.all(12),
        itemCount: orders.length,
        itemBuilder: (context, index) {
          final order = orders[index];
          final action = order.status == 'pending' || order.status == 'paid'
              ? 'Accept'
              : order.status == 'preparing'
                  ? 'Out for delivery'
                  : 'Complete delivery';
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Order #${order.id} · ${order.status.replaceAll('_', ' ')}',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 6),
                  Text(order.deliveryAddress),
                  Text(
                    '${order.paymentMode.toUpperCase()} · '
                    '₹${(order.totalCents / 100).toStringAsFixed(2)}',
                  ),
                  if (order.promisedAt != null)
                    Text(_countdown(order.promisedAt!)),
                  Align(
                    alignment: Alignment.centerRight,
                    child: FilledButton(
                      onPressed: () {
                        if (action == 'Accept') {
                          _accept(order);
                        } else if (action == 'Out for delivery') {
                          _startDelivery(order);
                        } else {
                          _complete(order);
                        }
                      },
                      child: Text(action),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _historyBody() {
    if (loading && history.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    return RefreshIndicator(
      onRefresh: _loadHistory,
      child: ListView(
        padding: const EdgeInsets.all(12),
        children: [
          Card(
            child: ListTile(
              title: const Text('Delivery earnings'),
              subtitle: Text('$completedDeliveries completed deliveries'),
              trailing: Text('₹${(earningsCents / 100).toStringAsFixed(2)}'),
            ),
          ),
          for (final order in history)
            Card(
              child: ListTile(
                title: Text('Order #${order.id}'),
                subtitle: Text(
                  '${order.deliveryAddress}\n'
                  'Delivered ${order.deliveredAt?.toLocal() ?? ''}',
                ),
                isThreeLine: true,
              ),
            ),
        ],
      ),
    );
  }

  String _countdown(DateTime promisedAt) {
    final remaining = promisedAt.difference(DateTime.now());
    if (remaining.isNegative) {
      final overdue = remaining.abs();
      return '10-minute promise missed by ${overdue.inMinutes}m ${overdue.inSeconds % 60}s';
    }
    return '10-minute promise: ${remaining.inMinutes}m ${remaining.inSeconds % 60}s remaining';
  }
}

class _DeliveryProofDialog extends StatefulWidget {
  const _DeliveryProofDialog();

  @override
  State<_DeliveryProofDialog> createState() => _DeliveryProofDialogState();
}

class _DeliveryProofDialogState extends State<_DeliveryProofDialog> {
  final otpController = TextEditingController();
  final picker = ImagePicker();
  XFile? photo;

  @override
  void dispose() {
    otpController.dispose();
    super.dispose();
  }

  Future<void> _takePhoto() async {
    final selected = await picker.pickImage(
      source: ImageSource.camera,
      imageQuality: 75,
      maxWidth: 1600,
    );
    if (selected != null && mounted) setState(() => photo = selected);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Confirm delivery'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: otpController,
              decoration:
                  const InputDecoration(labelText: 'Customer delivery OTP'),
              keyboardType: TextInputType.number,
              maxLength: 6,
              onChanged: (_) => setState(() {}),
            ),
            OutlinedButton.icon(
              onPressed: _takePhoto,
              icon: const Icon(Icons.camera_alt),
              label: Text(
                  photo == null ? 'Take delivery proof photo' : photo!.name),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: otpController.text.length != 6 || photo == null
              ? null
              : () => Navigator.pop(
                    context,
                    (
                      otp: otpController.text.trim(),
                      photoPath: photo!.path,
                    ),
                  ),
          child: const Text('Mark delivered'),
        ),
      ],
    );
  }
}
