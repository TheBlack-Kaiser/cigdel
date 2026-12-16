import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_database/firebase_database.dart';
import 'package:provider/provider.dart';
import 'dart:async';

import '../models/user.dart';
import '../services/api_service.dart';
import '../services/firebase_sync_service.dart';
import 'login_screen.dart';

class CustomerHomeScreen extends StatefulWidget {
  const CustomerHomeScreen({super.key});

  @override
  State<CustomerHomeScreen> createState() => _CustomerHomeScreenState();
}

class _CustomerHomeScreenState extends State<CustomerHomeScreen> {
  int tab = 0;
  bool loading = false;
  List<Product> products = [];
  List<Order> orders = [];
  final Map<int, int> cart = {};
  StreamSubscription<DatabaseEvent>? updatesSubscription;

  @override
  void initState() {
    super.initState();
    _load();
    _connectRealtime();
  }

  @override
  void dispose() {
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
        if (mounted) _load();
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

  Future<void> _load() async {
    setState(() => loading = true);
    try {
      final api = context.read<ApiService>();
      final results = await Future.wait([api.getProducts(), api.getOrders()]);
      if (!mounted) return;
      setState(() {
        products = results[0] as List<Product>;
        orders = results[1] as List<Order>;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  int get totalCents {
    var total = 0;
    for (final product in products) {
      total += product.priceCents * (cart[product.id] ?? 0);
    }
    return total;
  }

  Future<void> _checkout() async {
    final result =
        await showModalBottomSheet<({String address, String payment})>(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _CheckoutSheet(),
    );
    if (result == null || !mounted) return;
    try {
      final api = context.read<ApiService>();
      final order = await api.createOrder(
        deliveryAddress: result.address,
        paymentMode: result.payment,
        items: cart.entries
            .where((entry) => entry.value > 0)
            .map((entry) => {'product_id': entry.key, 'qty': entry.value})
            .toList(),
      );
      if (result.payment == 'upi') {
        final checkout = await api.createPaymentQr(order.id);
        if (!mounted) return;
        await showDialog<void>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text('Pay order #${order.id}'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Image.network(
                  checkout['qr_url'] as String,
                  height: 220,
                  errorBuilder: (_, __, ___) =>
                      const Text('Could not load the payment QR.'),
                ),
                const SizedBox(height: 12),
                Text('Amount: ₹${(order.totalCents / 100).toStringAsFixed(2)}'),
                const Text(
                    'The order updates after Razorpay confirms payment.'),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('Done'),
              ),
            ],
          ),
        );
      } else {
        _showMessage('Order #${order.id} placed. Pay cash on delivery.');
      }
      if (!mounted) return;
      setState(() => cart.clear());
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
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

  Widget _catalog() {
    if (loading && products.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (products.isEmpty) {
      return const Center(child: Text('No products are in stock right now.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(12),
        children: [
          for (final product in products)
            Card(
              child: ListTile(
                leading: product.imageUrl == null
                    ? const Icon(Icons.cookie_outlined, size: 40)
                    : Image.network(
                        product.imageUrl!.startsWith('http')
                            ? product.imageUrl!
                            : '$baseUrl${product.imageUrl}',
                        width: 52,
                        height: 52,
                        fit: BoxFit.cover,
                        errorBuilder: (_, __, ___) =>
                            const Icon(Icons.cookie_outlined, size: 40),
                      ),
                title: Text(product.brand),
                subtitle: Text(
                  '${product.type == 'box' ? 'Box' : 'Bar'} · '
                  '₹${(product.priceCents / 100).toStringAsFixed(2)} · '
                  '${product.stockQty} available',
                ),
                trailing: SizedBox(
                  width: 122,
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.end,
                    children: [
                      IconButton(
                        onPressed: (cart[product.id] ?? 0) == 0
                            ? null
                            : () => setState(() {
                                  final next = (cart[product.id] ?? 0) - 1;
                                  if (next == 0) {
                                    cart.remove(product.id);
                                  } else {
                                    cart[product.id] = next;
                                  }
                                }),
                        icon: const Icon(Icons.remove_circle_outline),
                      ),
                      Text('${cart[product.id] ?? 0}'),
                      IconButton(
                        onPressed: (cart[product.id] ?? 0) >= product.stockQty
                            ? null
                            : () => setState(
                                  () => cart[product.id] =
                                      (cart[product.id] ?? 0) + 1,
                                ),
                        icon: const Icon(Icons.add_circle_outline),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          const SizedBox(height: 90),
        ],
      ),
    );
  }

  Widget _orderHistory() {
    if (loading && orders.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (orders.isEmpty) {
      return const Center(child: Text('Your orders will appear here.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(12),
        itemCount: orders.length,
        itemBuilder: (context, index) {
          final order = orders[index];
          return Card(
            child: ListTile(
              title: Text(
                  'Order #${order.id} · ${order.status.replaceAll('_', ' ')}'),
              subtitle: Text(
                '${order.paymentMode.toUpperCase()} · '
                '₹${(order.totalCents / 100).toStringAsFixed(2)}\n'
                '${order.deliveryAddress}',
              ),
              isThreeLine: true,
              trailing: order.status == 'out_for_delivery'
                  ? IconButton(
                      tooltip: 'Send delivery OTP',
                      icon: const Icon(Icons.sms_outlined),
                      onPressed: () async {
                        try {
                          await context
                              .read<ApiService>()
                              .requestDeliveryOtp(order.id);
                          if (mounted) {
                            _showMessage('Delivery OTP sent to your phone.');
                          }
                        } on ApiException catch (error) {
                          if (mounted) _showMessage(error.message);
                        }
                      },
                    )
                  : null,
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isCatalog = tab == 0;
    return Scaffold(
      appBar: AppBar(
        title: Text(isCatalog ? 'Chocolate Delivery' : 'My orders'),
        actions: [
          IconButton(onPressed: _load, icon: const Icon(Icons.refresh)),
          IconButton(onPressed: _logout, icon: const Icon(Icons.logout)),
        ],
      ),
      body: isCatalog ? _catalog() : _orderHistory(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (index) => setState(() => tab = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.storefront), label: 'Shop'),
          NavigationDestination(
              icon: Icon(Icons.receipt_long), label: 'Orders'),
        ],
      ),
      floatingActionButton: isCatalog && cart.isNotEmpty
          ? FloatingActionButton.extended(
              onPressed: _checkout,
              icon: const Icon(Icons.shopping_cart_checkout),
              label:
                  Text('Checkout · ₹${(totalCents / 100).toStringAsFixed(2)}'),
            )
          : null,
    );
  }
}

class _CheckoutSheet extends StatefulWidget {
  const _CheckoutSheet();

  @override
  State<_CheckoutSheet> createState() => _CheckoutSheetState();
}

class _CheckoutSheetState extends State<_CheckoutSheet> {
  final addressController = TextEditingController();
  String paymentMode = 'upi';

  @override
  void dispose() {
    addressController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        20,
        20,
        20,
        MediaQuery.viewInsetsOf(context).bottom + 20,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Delivery details',
              style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 12),
          TextField(
            controller: addressController,
            decoration: const InputDecoration(
              labelText: 'Hostel and room',
              hintText: 'Hostel name, building, room number',
              border: OutlineInputBorder(),
            ),
            maxLines: 2,
          ),
          RadioListTile<String>(
            value: 'upi',
            groupValue: paymentMode,
            onChanged: (value) => setState(() => paymentMode = value!),
            title: const Text('UPI QR'),
          ),
          RadioListTile<String>(
            value: 'cod',
            groupValue: paymentMode,
            onChanged: (value) => setState(() => paymentMode = value!),
            title: const Text('Cash on delivery'),
          ),
          FilledButton(
            onPressed: () {
              final address = addressController.text.trim();
              if (address.length < 5) return;
              Navigator.pop(context, (address: address, payment: paymentMode));
            },
            child: const Text('Place order'),
          ),
        ],
      ),
    );
  }
}
