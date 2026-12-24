package com.example.monitoring.application

class SiteNotFound(host: String) : RuntimeException("Site $host not found")
