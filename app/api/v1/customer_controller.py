from fastapi import APIRouter, HTTPException, status
from typing import List
from app.schemas.customer_schema import CustomerCreate, CustomerResponse
from app.crud.customer_crud import create_customer, get_all_customers, delete_customer

router = APIRouter(
    prefix="/customers",
    tags=["Customers"]
)

@router.get("/", response_model=List[CustomerResponse])
def read_customers():
    return get_all_customers()

@router.post("/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_new_customer(customer: CustomerCreate):
    new_customer = create_customer(customer)
    if not new_customer:
        raise HTTPException(
            status_code=400, 
            detail="Failed to create customer. Email might be duplicate."
        )
    return new_customer

@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_customer(customer_id: str):
    deleted = delete_customer(customer_id)
    if not deleted:
         raise HTTPException(status_code=404, detail="Customer not found")
    return None
