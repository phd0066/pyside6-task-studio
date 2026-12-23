def fetch_proxy_ip(api_url, use_vpn=False, timeout=10, scheme="http"):
    """从 API 接口获取代理地址并规范化（兼容旧调用方式）"""
    from core.network import fetch_proxy_from_api

    proxy = fetch_proxy_from_api(
        api_url=api_url,
        scheme=scheme,
        use_vpn=use_vpn,
        timeout=timeout,
    )
    return proxy or None