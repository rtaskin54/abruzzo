# Glossary

**Abruzzo**: The brand whose products the site sells. Its owner already sells on Trendyol through their own seller account.

**Müşteri (Client)**: The owner of Abruzzo, who will judge the Demo and decide whether to take the site live. Not to be confused with **Alıcı**.

**Alıcı (Shopper)**: The end user who browses the site and buys products.

**Demo**: A clickable version of the site, shown to the Müşteri, with real Abruzzo products, a cart, membership and payment in test mode. No real money is charged.

**Canlı (Live)**: The site in production after the Müşteri approves it, with real payments, invoices and shipping.

**Kanal (Channel)**: A place where Abruzzo products are sold, such as Trendyol or the site. When stock is **shared**, a sale on one channel reduces the stock on the other.

**Ürün (Product)**: One color of a design, sold in one or more sizes. Each color of the same design is a separate **Ürün**, as on Trendyol; there is no color choice within an **Ürün**.
_Avoid_: Model, item

**Sipariş (Order)**: An **Alıcı**'s purchase of one or more **Ürün**s, with one payment method and one **Sipariş durumu** at a time.

**Sipariş durumu (Order status)**: Where a **Sipariş** stands: Ödeme bekleniyor, Onaylandı, Kargoda, Teslim edildi or İptal edildi. Moves only forward; Teslim edildi and İptal edildi are final.

**Onaylandı (Confirmed)**: The **Sipariş** may be prepared and shipped. It says nothing about payment: a Kapıda order is Onaylandı before it is paid, a Kart order only once paid.
_Avoid_: Ödendi (for this status)

**İptal (Cancellation)**: Ending a **Sipariş** before it ships; its stock goes back on sale. If it was paid, it comes with a **Para iadesi** and the **Sipariş** shows when.

**Para iadesi (Refund)**: Giving an **Alıcı** back the whole amount of a paid **Sipariş** (shipping included) as part of its **İptal**, before it ships. Only an admin starts it. Kart money goes back through iyzico; Havale money the admin sends from the bank. Returning a delivered **Ürün** within 14 days is a separate thing and not built yet.
_Avoid_: İade (alone: also means returning goods), kısmi iade

**Sepet (Cart)**: The **Ürün**s an **Alıcı** has chosen but not yet ordered, with a size and quantity each. Only what is on sale and in stock can be ordered from it.

**Tutar dökümü (Price breakdown)**: How a total is built: ara toplam, kargo, the payment method's extra fee (Kapıda ödeme farkı) and toplam. The **Sepet**, the payment page, the **Sipariş** and its e-mail all show the same one.
_Avoid_: Ödeme özeti
