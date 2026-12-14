package com.example.orders.domain

fun totalOfLines(lines: List<OrderLine>): Long =
    lines.sumOf { line -> line.unitPriceCents * line.quantity }
