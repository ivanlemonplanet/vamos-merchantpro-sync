"""
MerchantPro API klijent za vamos-merchantpro-sync.
Dokumentacija: Settings -> API and webhooks u MerchantPro admin panelu.
"""
import os
import time
import base64
import requests
import urllib3
from dotenv import load_dotenv

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(ENV_PATH)

MIN_DELAY_BETWEEN_CALLS = 0.3


class MerchantProClient:
    def __init__(self, shop_domain=None, api_user=None, api_password=None):
        shop_domain = (shop_domain or os.environ.get("MERCHANTPRO_SHOP_DOMAIN", "")).strip()
        if shop_domain and not shop_domain.startswith("http://") and not shop_domain.startswith("https://"):
            shop_domain = "https://" + shop_domain
        shop_domain = shop_domain.rstrip("/")

        api_user = (api_user or os.environ.get("MERCHANTPRO_API_USER", "")).strip()
        api_password = (api_password or os.environ.get("MERCHANTPRO_API_PASSWORD", "")).strip()

        if not shop_domain or not api_user or not api_password:
            raise ValueError(
                "Nedostaju MerchantPro kredencijali (MERCHANTPRO_SHOP_DOMAIN, MERCHANTPRO_API_USER, MERCHANTPRO_API_PASSWORD)"
            )

        self.base_url = f"{shop_domain}/api/v2/"

        credentials = f"{api_user}:{api_password}"
        encoded = base64.b64encode(credentials.encode()).decode()

        self.session = requests.Session()
        self.session.verify = False
        self.session.headers.update({
            "Authorization": f"Basic {encoded}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        self._last_call_time = 0

    def _throttle(self):
        elapsed = time.time() - self._last_call_time
        if elapsed < MIN_DELAY_BETWEEN_CALLS:
            time.sleep(MIN_DELAY_BETWEEN_CALLS - elapsed)
        self._last_call_time = time.time()

    def _request(self, method, endpoint, max_retries=4, **kwargs):
        backoff_delays = [3, 6, 12, 20]
        for attempt in range(max_retries + 1):
            self._throttle()
            resp = self.session.request(method, self.base_url + endpoint, timeout=60, **kwargs)

            if resp.status_code in (401, 403):
                raise RuntimeError(
                    f"MerchantPro auth greška ({resp.status_code}) za endpoint {endpoint} - proveri API User/Password."
                )

            if resp.status_code == 429:
                if attempt < max_retries:
                    delay = backoff_delays[attempt]
                    time.sleep(delay)
                    continue
                else:
                    raise RuntimeError("Prekoračen MerchantPro rate limit (429) i nakon svih pokušaja.")

            if resp.status_code >= 400:
                raise RuntimeError(f"MerchantPro API greška ({resp.status_code}): {resp.text}")

            if resp.status_code == 204 or not resp.content:
                return {}
            return resp.json()

    def get_products_by_supplier(self, supplier_id, limit=200):
        """
        Brzo preuzima sve proizvode određenog dobavljača sa MerchantPro sajta.
        """
        all_prods = []
        start = 0
        while True:
            resp = self._request("GET", f"products?supplier_id={supplier_id}&limit={limit}&start={start}")
            data = resp.get("data", [])
            if not data:
                break
            all_prods.extend(data)
            if not resp.get("meta", {}).get("links", {}).get("next"):
                break
            start += limit
        return all_prods

    def find_product_by_ext_ref(self, ext_ref):
        """
        Pronalazi proizvod po ext_ref (šifri dobavljača).
        """
        resp = self._request("GET", f"products?ext_ref={ext_ref}")
        data = resp.get("data", [])
        return data[0] if data else None

    def create_product(self, payload):
        """
        Kreira novi proizvod na MerchantPro.
        """
        return self._request("POST", "products", json=payload)

    def update_product(self, product_id, payload):
        """
        Ažurira postojeći proizvod po MerchantPro ID-ju.
        """
        return self._request("PATCH", f"products/{product_id}", json=payload)

    def get_categories(self, limit=100):
        """
        Preuzima sve kategorije sa sajta.
        """
        all_cats = []
        start = 0
        while True:
            resp = self._request("GET", f"categories?limit={limit}&start={start}")
            data = resp.get("data", [])
            if not data:
                break
            all_cats.extend(data)
            if not resp.get("meta", {}).get("links", {}).get("next"):
                break
            start += limit
        return all_cats

    def get_suppliers(self, limit=100):
        """
        Preuzima listu dobavljača sa sajta.
        """
        all_sups = []
        start = 0
        while True:
            resp = self._request("GET", f"suppliers?limit={limit}&start={start}")
            data = resp.get("data", [])
            if not data:
                break
            all_sups.extend(data)
            if not resp.get("meta", {}).get("links", {}).get("next"):
                break
            start += limit
        return all_sups

    def create_supplier(self, name):
        """
        Kreira novog dobavljača.
        """
        return self._request("POST", "suppliers", json={"name": name})
