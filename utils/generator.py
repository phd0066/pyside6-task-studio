import ipaddress
import random
import string
import time

from fake_useragent import UserAgent


def gen_username(gmail_email: str):
    """
    gmail 前缀 + 时间戳 + 随机4位
    """
    prefix = gmail_email.split("@")[0]
    ts = int(time.time())
    rand = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return f"{prefix}{ts}{rand}"


def gen_username_by_random():
    rand = ''.join(random.choices(string.ascii_lowercase + string.digits, k=9))
    return rand


def gen_password():
    """
    1 大写 + 1 小写 + 6 数字 + @
    """
    upper = random.choice(string.ascii_uppercase)
    lower = random.choice(string.ascii_lowercase)
    digits = ''.join(random.choices(string.digits, k=6))
    return f"{upper}{lower}{digits}@"


def generate_random_ipv4():
    """生成随机公网 IPv4 地址（排除内网、回环、链路本地、保留及多播段）"""
    while True:
        ip = (
            f"{random.randint(1, 223)}."
            f"{random.randint(0, 255)}."
            f"{random.randint(0, 255)}."
            f"{random.randint(1, 254)}"
        )
        addr = ipaddress.IPv4Address(ip)
        if addr.is_global:
            return ip


def generate_useragent():
    ua = UserAgent()
    useragent = ua.random
    return useragent