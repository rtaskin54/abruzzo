"""cart'ın dışarıya açtığı kancalar. cart başka uygulamayı import etmez; onlar buraya bağlanır."""
from django.dispatch import Signal

# Cart.priced() varyantları yüklemeden hemen önce gönderilir. orders buna bağlanıp yarım
# kalan kart ödemelerinin tuttuğu stoğu serbest bırakır (orders.apps.OrdersConfig.ready).
before_pricing = Signal()
