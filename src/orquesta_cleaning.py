from src.cleaning_table import *
from common.logger import get_logger

logger = get_logger(__file__)

def cleaning_data(dataframe):
    logger.info("Limpieza de datos iniciada")

    df_categories = cleaning_categories(dataframe)
    df_customercustomer_demo = cleaning_customer_customer_demo(dataframe)
    df_customerdemographics = cleaning_customer_demographics(dataframe)
    df_customers = cleaning_customers(dataframe)
    df_employees = cleaning_employees(dataframe)
    df_employees_territories = cleaning_employee_territories(dataframe)
    df_order_details = cleaning_order_details(dataframe)
    df_orders = cleaning_orders(dataframe)
    df_products = cleaning_products(dataframe)  
    df_regions = cleaning_regions(dataframe)
    df_shippers = cleaning_shippers(dataframe)
    df_suppliers = cleaning_suppliers(dataframe)
    df_territories = cleaning_territories(dataframe)
    


    tables = {
        "Categories": df_categories,
        "CustomerCustomerDemo": df_customercustomer_demo,
        "CustomerDemographics": df_customerdemographics,
        "Customers": df_customers,
        "Employees": df_employees,
        "EmployeeTerritories": df_employees_territories,
        "Order_Details": df_order_details,
        "Orders": df_orders,
        "Products": df_products,
        "Regions": df_regions,
        "Shippers": df_shippers,
        "Suppliers": df_suppliers,
        "Territories": df_territories,
    }

    return tables
