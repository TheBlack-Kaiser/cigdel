import './globals.css';

export const metadata = {
  title: 'Chocolate Delivery Admin',
  description: 'Chocolate Delivery administration dashboard',
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
