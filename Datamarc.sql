@startuml
hide circle
' Dimensiones
entity "dim_time" as dim_time {
  *time_key : bigint
  --
  date : date
  day : int
  month : int
  quarter : int
  year : int
}

entity "dim_geo" as dim_geo {
  *zip_prefix : int
  --
  city : varchar
  state : varchar
}

entity "dim_customer" as dim_customer {
  *customer_id : varchar
  --
  customer_unique_id : varchar
  customer_city : varchar
  customer_state : varchar
}

entity "dim_product" as dim_product {
  *product_id : varchar
  --
  product_category_name : varchar
  product_category_name_en : varchar
  product_weight_g : numeric
  product_length_cm : numeric
  product_height_cm : numeric
  product_width_cm : numeric
}

entity "dim_seller" as dim_seller {
  *seller_id : varchar
  --
  seller_city : varchar
  seller_state : varchar
}

' Fact
entity "fact_orders_sales" as fact {
  *fact_id : bigint
  --
  order_id : varchar
  time_key : bigint
  customer_id : varchar
  seller_id : varchar
  zip_prefix : int
  total_amount : numeric
  items_count : int
  freight_value : numeric
  payment_count : int
  review_score : int
  delivery_delay_days : int
  order_status : varchar
}

fact }-- dim_time : time_key
fact }-- dim_geo : zip_prefix
fact }-- dim_customer : customer_id
fact }-- dim_seller : seller_id
fact }-- dim_product : product_id
@enduml
