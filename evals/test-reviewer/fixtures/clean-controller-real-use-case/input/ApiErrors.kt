package com.example.orders.api

import com.example.orders.application.usecase.UnsupportedCurrency
import org.springframework.http.HttpStatus
import org.springframework.http.ProblemDetail
import org.springframework.web.bind.annotation.ExceptionHandler
import org.springframework.web.bind.annotation.RestControllerAdvice
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler

@RestControllerAdvice
class ApiErrors : ResponseEntityExceptionHandler() {

    @ExceptionHandler(UnsupportedCurrency::class)
    fun unsupportedCurrency(error: UnsupportedCurrency): ProblemDetail =
        ProblemDetail.forStatusAndDetail(HttpStatus.BAD_REQUEST, error.message!!)

    @ExceptionHandler(RuntimeException::class)
    fun unexpected(error: RuntimeException): ProblemDetail =
        ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR)
}
