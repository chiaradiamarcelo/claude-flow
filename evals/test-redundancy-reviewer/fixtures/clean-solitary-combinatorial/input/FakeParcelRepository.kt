package com.example.shipping.application

class FakeParcelRepository : ParcelRepository {
    private val parcels = mutableMapOf<String, Parcel>()

    fun save(parcel: Parcel) {
        parcels[parcel.orderId] = parcel
    }

    override fun parcelForOrder(orderId: String): Parcel? = parcels[orderId]
}
