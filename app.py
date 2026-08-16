import streamlit as st
import pandas as pd
from datetime import datetime
import os


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="KaarTech P2P Invoice Matching",
    page_icon="📊",
    layout="wide"
)


# ============================================================
# REVIEW STATUS STORAGE
# ============================================================

review_file = "review_status.csv"

if os.path.exists(review_file):

    saved_reviews = pd.read_csv(review_file)

else:

    saved_reviews = pd.DataFrame(
        columns=[
            "invoice_id",
            "review_status",
            "review_time"
        ]
    )


# ============================================================
# APPLICATION TITLE
# ============================================================

st.title("📊 Smart P2P Invoice Matching System")

st.write(
    "A Procure-to-Pay analytics application that performs "
    "3-way invoice matching between Purchase Orders, "
    "Goods Receipts and Supplier Invoices."
)


# ============================================================
# P2P PROCESS FLOW
# ============================================================

st.subheader("🔄 Procure-to-Pay Process")

st.markdown(
    """
    **Purchase Order (PO)**
    
    ↓
    
    **Goods Receipt (GR)**
    
    ↓
    
    **Supplier Invoice**
    
    ↓
    
    **3-Way Matching**
    
    ↓
    
    **Tolerance Check**
    
    ↓
    
    **MATCHED → Payment**
    
    **EXCEPTION → Risk Assessment → Review → Decision**
    """
)


# ============================================================
# LOAD CSV DATA
# ============================================================

purchase_orders = pd.read_csv(
    "data/purchase_orders.csv"
)

goods_receipts = pd.read_csv(
    "data/goods_receipts.csv"
)

invoices = pd.read_csv(
    "data/invoices.csv"
)


# ============================================================
# DATA VALIDATION
# ============================================================

required_po_columns = [
    "po_id",
    "po_quantity"
]

required_gr_columns = [
    "po_id",
    "received_quantity"
]

required_invoice_columns = [
    "invoice_id",
    "po_id",
    "invoice_quantity",
    "invoice_amount"
]

missing_po = [
    col for col in required_po_columns
    if col not in purchase_orders.columns
]

missing_gr = [
    col for col in required_gr_columns
    if col not in goods_receipts.columns
]

missing_invoice = [
    col for col in required_invoice_columns
    if col not in invoices.columns
]


if missing_po:

    st.error(
        "Missing columns in purchase_orders.csv: "
        + ", ".join(missing_po)
    )

    st.stop()


if missing_gr:

    st.error(
        "Missing columns in goods_receipts.csv: "
        + ", ".join(missing_gr)
    )

    st.stop()


if missing_invoice:

    st.error(
        "Missing columns in invoices.csv: "
        + ", ".join(missing_invoice)
    )

    st.stop()


# ============================================================
# MERGE PURCHASE ORDER + INVOICE
# ============================================================

merged = invoices.merge(
    purchase_orders,
    on="po_id",
    how="left",
    suffixes=("_invoice", "_po")
)


# ============================================================
# MERGE GOODS RECEIPT
# ============================================================

merged = merged.merge(
    goods_receipts,
    on="po_id",
    how="left"
)


# ============================================================
# NUMERIC CONVERSION
# ============================================================

numeric_columns = [
    "po_quantity",
    "received_quantity",
    "invoice_quantity",
    "invoice_amount"
]

for column in numeric_columns:

    if column in merged.columns:

        merged[column] = pd.to_numeric(
            merged[column],
            errors="coerce"
        )


# ============================================================
# HANDLE MISSING QUANTITIES
# ============================================================

merged["po_quantity"] = (
    merged["po_quantity"].fillna(0)
)

merged["received_quantity"] = (
    merged["received_quantity"].fillna(0)
)

merged["invoice_quantity"] = (
    merged["invoice_quantity"].fillna(0)
)

merged["invoice_amount"] = (
    merged["invoice_amount"].fillna(0)
)


# ============================================================
# QUANTITY DIFFERENCE
# ============================================================

merged["difference"] = (
    merged["invoice_quantity"]
    - merged["received_quantity"]
)


# ============================================================
# VARIANCE PERCENTAGE
# ============================================================

merged["variance_percent"] = 0.0

valid_po_quantity = (
    merged["po_quantity"] > 0
)

merged.loc[
    valid_po_quantity,
    "variance_percent"
] = (
    merged.loc[
        valid_po_quantity,
        "difference"
    ].abs()
    /
    merged.loc[
        valid_po_quantity,
        "po_quantity"
    ]
) * 100


# ============================================================
# BUSINESS TOLERANCE
# ============================================================

tolerance = 5


# ============================================================
# RISK CALCULATION
# ============================================================

def calculate_risk(variance):

    if variance >= 20:

        return "HIGH"

    elif variance >= 10:

        return "MEDIUM"

    else:

        return "LOW"


merged["risk"] = (
    merged["variance_percent"]
    .apply(calculate_risk)
)


# ============================================================
# 3-WAY MATCHING LOGIC
# ============================================================

def get_matching_result(row):

    po_qty = row["po_quantity"]

    received_qty = row["received_quantity"]

    invoice_qty = row["invoice_quantity"]


    # Missing data

    if (
        pd.isna(po_qty)
        or pd.isna(received_qty)
        or pd.isna(invoice_qty)
    ):

        return "DATA MISSING"


    # Complete three-way match

    if (
        invoice_qty == received_qty
        and received_qty == po_qty
    ):

        return "FULL MATCH"


    # Invoice and GR agree, but both are less than PO

    elif (
        invoice_qty == received_qty
        and received_qty < po_qty
    ):

        return "PARTIAL MATCH"


    # Invoice quantity is higher than received quantity

    elif invoice_qty > received_qty:

        return "INVOICE QUANTITY HIGH"


    # Invoice quantity is lower than received quantity

    elif invoice_qty < received_qty:

        return "INVOICE QUANTITY LOW"


    else:

        return "QUANTITY MISMATCH"


merged["matching_result"] = (
    merged.apply(
        get_matching_result,
        axis=1
    )
)


# ============================================================
# INVOICE STATUS
# ============================================================

merged["status"] = (
    merged["variance_percent"]
    .apply(
        lambda x:
        "MATCHED"
        if x <= tolerance
        else "EXCEPTION"
    )
)


# ============================================================
# EXCEPTION DATA
# ============================================================

exceptions = merged[
    merged["status"] == "EXCEPTION"
].copy()


# ============================================================
# EXCEPTION REASON
# ============================================================

def calculate_reason(row):

    invoice_qty = row["invoice_quantity"]

    received_qty = row["received_quantity"]

    po_qty = row["po_quantity"]


    if invoice_qty > received_qty:

        return (
            "Invoice quantity exceeds "
            "received quantity"
        )


    elif invoice_qty < received_qty:

        return (
            "Invoice quantity is less than "
            "received quantity"
        )


    elif received_qty > po_qty:

        return (
            "Received quantity exceeds "
            "Purchase Order quantity"
        )


    else:

        return "Quantity mismatch"


exceptions["reason"] = (
    exceptions.apply(
        calculate_reason,
        axis=1
    )
)


# ============================================================
# KPI CALCULATIONS
# ============================================================

total_invoices = len(merged)


matched_invoices = (
    merged["status"] == "MATCHED"
).sum()


exception_invoices = (
    merged["status"] == "EXCEPTION"
).sum()


if total_invoices > 0:

    exception_rate = (
        exception_invoices
        / total_invoices
    ) * 100

else:

    exception_rate = 0


total_invoice_value = (
    merged["invoice_amount"].sum()
)


exception_value = (
    exceptions["invoice_amount"].sum()
    if not exceptions.empty
    else 0
)


high_risk_count = (
    (
        exceptions["risk"] == "HIGH"
    ).sum()
    if not exceptions.empty
    else 0
)


# ============================================================
# BUSINESS PERFORMANCE DASHBOARD
# ============================================================

st.subheader(
    "📊 Business Performance Dashboard"
)


# ------------------------------------------------------------
# KPI ROW 1
# ------------------------------------------------------------

col1, col2, col3, col4 = st.columns(4)


with col1:

    st.metric(
        "Total Invoices",
        total_invoices
    )


with col2:

    st.metric(
        "Matched",
        matched_invoices
    )


with col3:

    st.metric(
        "Exceptions",
        exception_invoices
    )


with col4:

    st.metric(
        "Exception Rate",
        f"{exception_rate:.1f}%"
    )


# ------------------------------------------------------------
# KPI ROW 2
# ------------------------------------------------------------

col1, col2, col3 = st.columns(3)


with col1:

    st.metric(
        "Total Invoice Value",
        f"₹{total_invoice_value:,.0f}"
    )


with col2:

    st.metric(
        "Exception Value",
        f"₹{exception_value:,.0f}"
    )


with col3:

    st.metric(
        "High-Risk Exceptions",
        high_risk_count
    )


# ============================================================
# INVOICE STATUS OVERVIEW
# ============================================================

st.subheader(
    "📊 Invoice Status Overview"
)


status_counts = (
    merged["status"]
    .value_counts()
)


st.bar_chart(
    status_counts
)


# ============================================================
# RISK DISTRIBUTION
# ============================================================

st.subheader(
    "⚠️ Risk Distribution"
)


if not exceptions.empty:

    risk_counts = (
        exceptions["risk"]
        .value_counts()
    )

    st.bar_chart(
        risk_counts
    )

else:

    st.info(
        "No exception risk data available."
    )


# ============================================================
# EXCEPTION FILTERS
# ============================================================

st.subheader(
    "🔎 Exception Filters"
)


filter_col1, filter_col2 = (
    st.columns(2)
)


# ------------------------------------------------------------
# SUPPLIER FILTER
# ------------------------------------------------------------

with filter_col1:

    if not exceptions.empty:

        supplier_options = (
            ["All Suppliers"]
            +
            sorted(
                exceptions[
                    "supplier_invoice"
                ]
                .dropna()
                .astype(str)
                .unique()
                .tolist()
            )
        )

        selected_supplier = (
            st.selectbox(
                "Select Supplier",
                supplier_options
            )
        )

    else:

        selected_supplier = (
            "All Suppliers"
        )


# ------------------------------------------------------------
# RISK FILTER
# ------------------------------------------------------------

with filter_col2:

    if not exceptions.empty:

        risk_options = (
            ["All Risks"]
            +
            sorted(
                exceptions[
                    "risk"
                ]
                .dropna()
                .astype(str)
                .unique()
                .tolist()
            )
        )

        selected_risk = (
            st.selectbox(
                "Select Risk Level",
                risk_options
            )
        )

    else:

        selected_risk = "All Risks"


# ============================================================
# APPLY EXCEPTION FILTERS
# ============================================================

filtered_exceptions = (
    exceptions.copy()
)


if (
    selected_supplier
    != "All Suppliers"
):

    filtered_exceptions = (
        filtered_exceptions[
            filtered_exceptions[
                "supplier_invoice"
            ]
            .astype(str)
            ==
            selected_supplier
        ]
    )


if (
    selected_risk
    != "All Risks"
):

    filtered_exceptions = (
        filtered_exceptions[
            filtered_exceptions[
                "risk"
            ]
            .astype(str)
            ==
            selected_risk
        ]
    )


# ============================================================
# EXCEPTION MANAGEMENT QUEUE
# ============================================================

st.subheader(
    "⚠️ Exception Management Queue"
)


if not filtered_exceptions.empty:

    exception_display_columns = [
        "invoice_id",
        "po_id",
        "supplier_invoice",
        "po_quantity",
        "received_quantity",
        "invoice_quantity",
        "difference",
        "variance_percent",
        "risk",
        "matching_result",
        "invoice_amount",
        "reason"
    ]


    st.dataframe(
        filtered_exceptions[
            exception_display_columns
        ],
        use_container_width=True
    )

else:

    st.success(
        "No invoice exceptions found "
        "for the selected filters."
    )


# ============================================================
# EXCEPTION DETAIL VIEW
# ============================================================

st.subheader(
    "🔍 Exception Details"
)


if not filtered_exceptions.empty:

    selected_invoice = (
        st.selectbox(
            "Select an Exception Invoice",
            filtered_exceptions[
                "invoice_id"
            ].tolist()
        )
    )


    selected_row = (
        filtered_exceptions[
            filtered_exceptions[
                "invoice_id"
            ]
            == selected_invoice
        ]
        .iloc[0]
    )


    # ========================================================
    # INVOICE INFORMATION
    # ========================================================

    st.write(
        "### Invoice Information"
    )


    col1, col2, col3 = (
        st.columns(3)
    )


    with col1:

        st.write("**Invoice ID**")

        st.write(
            selected_row[
                "invoice_id"
            ]
        )


    with col2:

        st.write("**PO ID**")

        st.write(
            selected_row[
                "po_id"
            ]
        )


    with col3:

        st.write("**Supplier**")

        st.write(
            selected_row[
                "supplier_invoice"
            ]
        )


    # ========================================================
    # 3-WAY MATCHING DETAILS
    # ========================================================

    st.write(
        "### 🔄 3-Way Matching Details"
    )


    col1, col2, col3 = (
        st.columns(3)
    )


    with col1:

        st.metric(
            "PO Quantity",
            selected_row[
                "po_quantity"
            ]
        )


    with col2:

        st.metric(
            "Received Quantity",
            selected_row[
                "received_quantity"
            ]
        )


    with col3:

        st.metric(
            "Invoice Quantity",
            selected_row[
                "invoice_quantity"
            ]
        )


    st.write(
        f"**Matching Result:** "
        f"{selected_row['matching_result']}"
    )


    # ========================================================
    # EXCEPTION INFORMATION
    # ========================================================

    st.write(
        "### ⚠️ Exception Information"
    )


    col1, col2, col3 = (
        st.columns(3)
    )


    with col1:

        st.metric(
            "Difference",
            selected_row[
                "difference"
            ]
        )


    with col2:

        st.metric(
            "Variance",
            f"{selected_row['variance_percent']:.1f}%"
        )


    with col3:

        st.metric(
            "Invoice Amount",
            f"₹{selected_row['invoice_amount']:,.0f}"
        )


    # ========================================================
    # BUSINESS ASSESSMENT
    # ========================================================

    st.write(
        "### 🧠 Business Assessment"
    )


    st.write(
        f"**Risk Level:** "
        f"{selected_row['risk']}"
    )


    st.write(
        f"**Reason:** "
        f"{selected_row['reason']}"
    )


    st.write(
        f"**Allowed Tolerance:** "
        f"{tolerance}%"
    )


    # ========================================================
    # RECOMMENDATION
    # ========================================================

    st.write(
        "### 💡 Recommended Action"
    )


    variance = (
        selected_row[
            "variance_percent"
        ]
    )


    if selected_row["risk"] == "HIGH":

        recommendation = (
            "High-risk variance detected. "
            "Hold the invoice for manual review "
            "before payment."
        )


    elif selected_row["risk"] == "MEDIUM":

        recommendation = (
            "Medium-risk variance detected. "
            "Verify the goods receipt and invoice "
            "before payment."
        )


    else:

        recommendation = (
            "Low-risk exception detected. "
            "Verify the discrepancy before payment."
        )


    st.warning(
        recommendation
    )


    # ========================================================
    # REVIEW ACTION
    # ========================================================

    st.write(
        "### 📝 Review Action"
    )


    if (
        "review_status"
        not in st.session_state
    ):

        st.session_state.review_status = {}


    # Load current status

    current_status = (
        st.session_state
        .review_status
        .get(
            selected_invoice,
            "Pending Review"
        )
    )


    status_options = [
        "Pending Review",
        "Under Investigation",
        "Approved",
        "Rejected"
    ]


    action_status = (
        st.selectbox(
            "Update Exception Status",
            status_options,
            index=status_options.index(
                current_status
            ),
            key=f"status_{selected_invoice}"
        )
    )


    st.session_state.review_status[
        selected_invoice
    ] = action_status


    st.write(
        f"Current Review Status: "
        f"**{action_status}**"
    )


    # ========================================================
    # SUBMIT REVIEW
    # ========================================================

    if st.button(
        "Submit Review",
        type="primary"
    ):


        new_review = pd.DataFrame(
            [
                {
                    "invoice_id":
                        selected_invoice,

                    "review_status":
                        action_status,

                    "review_time":
                        datetime.now()
                        .strftime(
                            "%Y-%m-%d %H:%M:%S"
                        )
                }
            ]
        )


        if os.path.exists(
            review_file
        ):

            old_reviews = (
                pd.read_csv(
                    review_file
                )
            )


            old_reviews = (
                old_reviews[
                    old_reviews[
                        "invoice_id"
                    ].astype(str)
                    != str(
                        selected_invoice
                    )
                ]
            )


            reviews = pd.concat(
                [
                    old_reviews,
                    new_review
                ],
                ignore_index=True
            )


        else:

            reviews = new_review


        reviews.to_csv(
            review_file,
            index=False
        )


        # Update current in-memory data

        saved_reviews = reviews


        st.session_state.review_status[
            selected_invoice
        ] = action_status


        st.success(
            f"Review submitted successfully "
            f"for {selected_invoice}"
        )


else:

    st.info(
        "No invoice exceptions available "
        "for the selected filters."
    )


# ============================================================
# REVIEW STATUS SUMMARY
# ============================================================

st.subheader(
    "📋 Review Status Summary"
)


if os.path.exists(
    review_file
):

    latest_reviews = pd.read_csv(
        review_file
    )


    if not latest_reviews.empty:

        review_status_counts = (
            latest_reviews[
                "review_status"
            ]
            .value_counts()
        )


        st.bar_chart(
            review_status_counts
        )


        # ----------------------------------------------------
        # REVIEW TABLE
        # ----------------------------------------------------

        review_data = []


        for _, review in (
            latest_reviews.iterrows()
        ):


            invoice_id = (
                review[
                    "invoice_id"
                ]
            )


            matching_row = (
                exceptions[
                    exceptions[
                        "invoice_id"
                    ].astype(str)
                    ==
                    str(invoice_id)
                ]
            )


            if not matching_row.empty:

                matching_row = (
                    matching_row.iloc[0]
                )


                review_data.append(
                    {
                        "Invoice ID":
                            invoice_id,

                        "PO ID":
                            matching_row[
                                "po_id"
                            ],

                        "Supplier":
                            matching_row[
                                "supplier_invoice"
                            ],

                        "Risk":
                            matching_row[
                                "risk"
                            ],

                        "Variance":
                            (
                                f"{matching_row['variance_percent']:.1f}%"
                            ),

                        "Matching Result":
                            matching_row[
                                "matching_result"
                            ],

                        "Review Status":
                            review[
                                "review_status"
                            ],

                        "Review Time":
                            review[
                                "review_time"
                            ]
                    }
                )


        if review_data:

            review_df = pd.DataFrame(
                review_data
            )


            st.dataframe(
                review_df,
                use_container_width=True
            )


        else:

            st.info(
                "No matching exception "
                "records found."
            )


    else:

        st.info(
            "No reviews have been submitted yet."
        )


else:

    st.info(
        "No reviews have been submitted yet."
    )


# ============================================================
# SOURCE DATA
# ============================================================

with st.expander(
    "📂 View Source Data"
):


    st.write(
        "### Purchase Orders"
    )


    st.dataframe(
        purchase_orders,
        use_container_width=True
    )


    st.write(
        "### Goods Receipts"
    )


    st.dataframe(
        goods_receipts,
        use_container_width=True
    )


    st.write(
        "### Supplier Invoices"
    )


    st.dataframe(
        invoices,
        use_container_width=True
    )


# ============================================================
# FINAL INVOICE FILTERS
# ============================================================

st.subheader(
    "🔎 Invoice Matching Results"
)


filter_col1, filter_col2, filter_col3 = (
    st.columns(3)
)


# ------------------------------------------------------------
# STATUS FILTER
# ------------------------------------------------------------

with filter_col1:

    status_filter = (
        st.selectbox(
            "Invoice Status",
            [
                "All",
                "MATCHED",
                "EXCEPTION"
            ]
        )
    )


# ------------------------------------------------------------
# RISK FILTER
# ------------------------------------------------------------

with filter_col2:

    risk_filter = (
        st.selectbox(
            "Risk Level",
            [
                "All",
                "HIGH",
                "MEDIUM",
                "LOW"
            ]
        )
    )


# ------------------------------------------------------------
# SUPPLIER FILTER
# ------------------------------------------------------------

with filter_col3:

    supplier_filter = (
        st.selectbox(
            "Supplier",
            (
                ["All"]
                +
                sorted(
                    merged[
                        "supplier_invoice"
                    ]
                    .dropna()
                    .astype(str)
                    .unique()
                    .tolist()
                )
            )
        )
    )


# ============================================================
# APPLY FINAL FILTERS
# ============================================================

filtered_data = (
    merged.copy()
)


if status_filter != "All":

    filtered_data = (
        filtered_data[
            filtered_data[
                "status"
            ]
            == status_filter
        ]
    )


if risk_filter != "All":

    filtered_data = (
        filtered_data[
            filtered_data[
                "risk"
            ]
            == risk_filter
        ]
    )


if supplier_filter != "All":

    filtered_data = (
        filtered_data[
            filtered_data[
                "supplier_invoice"
            ].astype(str)
            == supplier_filter
        ]
    )


# ============================================================
# DISPLAY FINAL MATCHING RESULTS
# ============================================================

if not filtered_data.empty:

    result_columns = [
        "invoice_id",
        "po_id",
        "supplier_invoice",
        "po_quantity",
        "received_quantity",
        "invoice_quantity",
        "difference",
        "variance_percent",
        "risk",
        "matching_result",
        "status"
    ]

    st.dataframe(
        filtered_data[
            result_columns
        ],
        use_container_width=True
    )


    # ========================================================
    # DOWNLOAD REPORT
    # ========================================================

    st.write("### 📥 Download Report")

    download_data = filtered_data[
        result_columns
    ].copy()

    csv_data = download_data.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="📥 Download Matching Report",
        data=csv_data,
        file_name="P2P_Invoice_Matching_Report.csv",
        mime="text/csv"
    )


else:

    st.info(
        "No invoices match the selected filters."
    )