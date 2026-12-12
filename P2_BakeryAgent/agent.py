import sqlite3
import streamlit as st
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langchain.messages import SystemMessage
from langgraph.graph import MessagesState,START,END, StateGraph
from langgraph.prebuilt import ToolNode,tools_condition
from langgraph.checkpoint.memory import InMemorySaver

from bakery_db import DB
load_dotenv()

# Get Product Details
def getProduct(item: str) -> dict | None:
    """Look up one product by name (case-insensitive). Returns None if not found."""
    row = DB.execute(
        "SELECT id, name, price, stock FROM products WHERE lower(name) = lower(?)", (item.strip(),)
    ).fetchone()
    if row is None:
        return None
    return {"id": row[0], "name": row[1], "price": row[2], "stock": row[3]}

# Check Stock Tool
@tool
def checkStock(item : str) -> str:
    """Get price and stock for bakery item using name"""
    row = getProduct(item)
    if row is None:
        return f"{item} is not in our menu"
    return f"{row['name']} is of {row['price']} Rs. and we have {row['stock']} in stock"

#Place Order Tool
@tool
def placeOrder(item: str, quantity: int, ) -> str:
    """Place order for bakery item. Always check stock first if quantity in stock"""
    if quantity<=0:
        return "quantity must be atleast 1"
    row = getProduct(item)
    if row is None:
        return f"Order failed: '{item}' is not on the menu."
    if row['stock'] < quantity:
        return f"Order failed: only {row['stock']} {row['name']}s in stock."

    DB.execute(
        "UPDATE products SET stock = stock - ? WHERE id = ?", (quantity, row['id'])
    )
    cur = DB.execute(
        "INSERT INTO orders (product_id, quantity) VALUES (?, ?)", (row['id'], quantity)
    )
    DB.commit()
    return f"""Order #{cur.lastrowid} placed: {quantity} {row['name']}. \n
    Total bill: {quantity * row['price']} Rs."""

# Tool for other queries
@tool
def otherQueries(query : str) -> str:
    """Run a read-only SQL SELECT query on the bakery database.
    Use it for questions about the menu, prices, eggless items or past sales. 
    SCHEMA:
        products(id, name, category['cakes','cheesecakes','pastry'], price, stock)
        orders(id, product_id -> products.id, quantity, order_date [YYYY-MM-DD])
    """
    q = query.strip().rstrip(";")
    # Guardrail: only allow a single SELECT statement
    if not q.lower().startswith("select") or ";" in q:
        return "Error: only a single SELECT query is allowed."
    try:
        cur = DB.execute(q + " LIMIT 20" if "limit" not in q.lower() else q)
        cols = [c[0] for c in cur.description]
        rows = cur.fetchall()
        if rows:
            lines = []
            for row in rows:
                pairs = [f"{col}: {val}" for col, val in zip(cols, row)]  
                lines.append(", ".join(pairs))                            
            return "\n".join(lines)
        
        return "No rows returned."
    except sqlite3.Error as e:
        # Return the error so the LLM can fix its own SQL and retry
        return f"SQL error: {e}. Fix the query and try again."

# LangGraph setup
TOOLS = [checkStock, otherQueries, placeOrder]
def agentNode(state: MessagesState):
    """The LLM decides to call the tools or answer."""
    messages = [SystemMessage(content=f"""You are a friendly assistant for Sim's Bakery.
            - Use tools for any fact about products, stock, prices or sales. Never guess.
            - Check stock before placing an order.
            - If a SQL query fails, read the error, fix the query and retry.
            - Keep answers short. Prices are in Indian Rupees (Rs).
            Database SCHEMA:
                products(id, name, category, price, stock)
                orders(id, product_id -> products.id, quantity, order_date [YYYY-MM-DD])
            """)]+state['messages']
    llm = ChatGroq(model="openai/gpt-oss-120b",temperature=1)
    llm_with_tools = llm.bind_tools(TOOLS)
    return {"messages":llm_with_tools.invoke(messages)}

# st starts script from top everytime something clicked so cache the memory
@st.cache_resource 
def buildGraph():
    builder = StateGraph(MessagesState)
    builder.add_node("agent",agentNode)
    builder.add_node("tools",ToolNode(TOOLS))
    builder.add_edge(START,"agent")
    builder.add_conditional_edges("agent",tools_condition)
    builder.add_edge("tools", "agent") 
    builder.add_edge("agent",END)
    graph = builder.compile(checkpointer=InMemorySaver())
    return graph

# Streamlit config
st.title("Sim's Bakery 🍰",text_alignment="center")
st.set_page_config(page_title="Sim's Bakery", page_icon="🍰")
st.sidebar.title("User Info")
st.session_state.thread_id = st.sidebar.text_input("Enter you user ID").strip()
password = st.sidebar.text_input("Enter your password",type="password").strip()

if st.sidebar.button("Login"):
    if not st.session_state.thread_id or not password:
        st.error("Please Enter the correct credentials")
    
if query := st.chat_input(f"Hi {st.session_state.thread_id}, How can I help you?"):
    graph = buildGraph()
    output = graph.invoke({"messages": [("user", query)]},config={"configurable": {"thread_id":st.session_state.thread_id}})
    # st.markdown(output['messages'][-1].content)
    st.markdown(output['messages'][-1].content.replace("\n", "  \n"))