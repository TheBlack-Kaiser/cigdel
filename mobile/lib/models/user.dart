class User {
  final int id;
  final String phone;
  final String? name;
  final String role;
  final bool active;

  User({
    required this.id,
    required this.phone,
    this.name,
    this.role = 'customer',
    this.active = true,
  });

  factory User.fromJson(Map<String, dynamic> json) => User(
        id: json['id'],
        phone: json['phone'],
        name: json['name'],
        role: json['role'] ?? 'customer',
        active: json['active'] ?? true,
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'phone': phone,
        'name': name,
        'role': role,
        'active': active,
      };
}

class Product {
  final int id;
  final String brand;
  final String type;
  final int priceCents;
  final int stockQty;
  final String? imageUrl;
  final bool active;

  Product(
      {required this.id,
      required this.brand,
      required this.type,
      required this.priceCents,
      required this.stockQty,
      this.imageUrl,
      this.active = true});

  factory Product.fromJson(Map<String, dynamic> json) => Product(
        id: json['id'],
        brand: json['brand'],
        type: json['type'],
        priceCents: json['price_cents'],
        stockQty: json['stock_qty'],
        imageUrl: json['image_url'],
        active: json['active'] ?? true,
      );
}

class OrderItem {
  final int id;
  final int productId;
  final int qty;
  final int unitPriceCents;

  OrderItem(
      {required this.id,
      required this.productId,
      required this.qty,
      required this.unitPriceCents});

  factory OrderItem.fromJson(Map<String, dynamic> json) => OrderItem(
        id: json['id'],
        productId: json['product_id'],
        qty: json['qty'],
        unitPriceCents: json['unit_price_cents'],
      );
}

class Order {
  final int id;
  final int userId;
  final int totalCents;
  final String paymentMode;
  final String status;
  final String? qrUrl;
  final String deliveryAddress;
  final int? assignedTo;
  final DateTime? promisedAt;
  final DateTime? deliveredAt;
  final String? proofPhotoUrl;
  final List<OrderItem> items;

  Order({
    required this.id,
    required this.userId,
    required this.totalCents,
    required this.paymentMode,
    required this.status,
    this.qrUrl,
    required this.deliveryAddress,
    this.assignedTo,
    this.promisedAt,
    this.deliveredAt,
    this.proofPhotoUrl,
    required this.items,
  });

  factory Order.fromJson(Map<String, dynamic> json) => Order(
        id: json['id'],
        userId: json['user_id'],
        totalCents: json['total_cents'],
        paymentMode: json['payment_mode'],
        status: json['status'],
        qrUrl: json['qr_url'],
        deliveryAddress: json['delivery_address'],
        assignedTo: json['assigned_to'],
        promisedAt: json['promised_at'] == null
            ? null
            : DateTime.parse(json['promised_at']),
        deliveredAt: json['delivered_at'] == null
            ? null
            : DateTime.parse(json['delivered_at']),
        proofPhotoUrl: json['proof_photo_url'],
        items: (json['items'] as List? ?? const [])
            .map((e) => OrderItem.fromJson(e))
            .toList(),
      );
}
