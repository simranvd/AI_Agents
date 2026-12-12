from langchain_core.messages import AIMessage,HumanMessage
from langchain_groq import ChatGroq
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate,MessagesPlaceholder
import streamlit as st
from langchain_groq import ChatGroq
from langchain_core.chat_history import InMemoryChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory

load_dotenv()

# Store session details
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "store" not in st.session_state:
    st.session_state.store = {}

def get_session_history(session_id : str) -> InMemoryChatMessageHistory:
    if session_id not in st.session_state.store:
        st.session_state.store[session_id] = InMemoryChatMessageHistory()
    return st.session_state.store[session_id]

def generateResponse():
    prompt = ChatPromptTemplate.from_messages([
        ("system","""You are a helpful assistant for a bakery online delivery app called Sim's Bakery . 
            Please answer the query in 10-20 words only
            If the query is not related to a privous orders, food suggestion or payment
            answer with something more appropriate and crispy without answering the query
            You cannot place a order"""),
        MessagesPlaceholder(variable_name="history"),
        ("human","{query}")
    ])
    
    llm = ChatGroq(model="openai/gpt-oss-20b")
    parser = StrOutputParser()
    chain = prompt | llm | parser

    # chaining history
    llm_with_history = RunnableWithMessageHistory(
    chain, 
    get_session_history,
    input_messages_key="query",
    history_messages_key="history")

    return llm_with_history

# Streamlit config
st.title("Sim's Bakery HelpDesk 🍰",text_alignment="center")
st.set_page_config(page_title="Sim's Bakery", page_icon="🍰")

st.sidebar.title("User Info")
session_id = st.sidebar.text_input("Enter you user ID").strip()
password = st.sidebar.text_input("Enter your password",type="password").strip()

if st.sidebar.button("Login"):
    if not session_id or not password:
        st.error("Please Enter the correct credentials")
    else:
        st.session_state.logged_in = True
        st.session_state.session_id = session_id
        st.rerun()
        

if st.session_state.logged_in:
    if query := st.chat_input(f"Hi {session_id}, How can I help you?"):
        output = generateResponse().invoke({"query":query},config={"configurable": {"session_id": session_id}})
        for msg in st.session_state.store[session_id].messages:
            if isinstance(msg,HumanMessage):
                with st.chat_message("user",avatar="user"):
                    st.markdown(msg.content)
            if isinstance(msg,AIMessage):
                            with st.chat_message("assistant",avatar="assistant"):
                                st.markdown(msg.content)