package com.example.invoices.adapters

fun invoicesOfAccount(): String =
    "FROM invoices i WHERE i.account_id = :accountId"
