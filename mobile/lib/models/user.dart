class User {
  final int id;
  final String phone;
  final String? name;
  final bool ageVerified;

  User({required this.id, required this.phone, this.name, this.ageVerified = false});

  factory User.fromJson(Map<String, dynamic> json) => User(
    id: json['id'],
    phone: json['phone'],
    name: json['name'],
    ageVerified: json['age_verified'] == 1,
  );
}

class Product {
  final int id;
  final String brand;
  final String type; // box or single
  final int priceCents;
  final int stockQty;
  final String? imageUrl;

  Product({required this.id, required this.brand, required this.type, required this.priceCents, required this.stockQty, this.imageUrl});

  factory Product.fromJson(Map<String, dynamic> json) => Product(
    id: json['id'],
    brand: json['brand'],
    type: json['type'],
    priceCents: json['price_cents'],
    stockQty: json['stock_qty'],
    imageUrl: json['image_url'],
  );
}

class OrderItem {
  final int id;
  final int productId;
  final int qty;
  final int unitPriceCents;

  OrderItem({required this.id, required this.productId, required this.qty, required this.unitPriceCents});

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
  final List<OrderItem> items;

  Order({required this.id, required this.userId, required this.totalCents, required this.paymentMode, required this.status, this.qrUrl, required this.deliveryAddress, required this.items});

  factory Order.fromJson(Map<String, dynamic> json) => Order(
    id: json['id'],
    userId: json['user_id'],
    totalCents: json['total_cents'],
    paymentMode: json['payment_mode'],
    status: json['status'],
    qrUrl: json['qr_url'],
    deliveryAddress: json['delivery_address'],
    items: (json['items'] as List).map((e) => OrderItem.fromJson(e)).toList(),
  );
}
