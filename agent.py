# importing necessary functionality
import os
import random
from dotenv import load_dotenv
from langchain import hub
from langchain.agents import AgentExecutor, create_structured_chat_agent
from langchain.memory import ConversationBufferMemory
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.tools import Tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.tools import StructuredTool
from pydantic import BaseModel, Field
from pathlib import Path

# Vercel logs cleanup thingy
os.environ["LANGCHAIN_TRACING_V2"] = "false"

# Generic pathing logic
base_path = Path(__file__).parent 
data_file = base_path / "order_record.txt"

# Loading API key through .env file
load_dotenv()

# Tools go here
# Order Tracking
def get_order_status(orderID):
    # Loading data from .txt file into a dictionary
    datadict = {}
    with open(data_file, "r") as f:
        for line in f:
            (key, val) = line.split(",")
            datadict[key] = val

    # Searching the dictionary
    if (orderID.strip().upper() in datadict):
        status = datadict[orderID.strip().upper()]
        #return status
        return f"Order {orderID} has the current status: {status.strip()}."
    return ("Order not found.")

# Return Processing
class ReturnInput(BaseModel):
    order_id: str = Field(description="The ORDXXXXXX ID from the user")
    reason: str = Field(description="The user's reason for returning the item")
def process_returns(order_id: str, reason: str = "None Given"):
    datadict = {}
    path = data_file
    
    try:
        with open(path, "r") as f:
            for line in f:
                if "," in line:
                    key, val = line.strip().split(",")
                    datadict[key.strip().upper()] = val
    except FileNotFoundError:
        return "Error: Database file not found."

    clean_id = order_id.strip().upper()
    
    if clean_id in datadict:
        # Generate random 6-digit code correctly
        ret_suffix = "".join([str(random.randint(0, 9)) for _ in range(6)])
        return f"Return approved. Return ID: RET{ret_suffix}. Reason logged: {reason}"
    
    return f"Order {order_id} not found in our records."

tools = [
    Tool(
        name="get_order_status",  
        func=get_order_status,  
        description= "Retrieves the current status of an order using its order ID. "
                "If the order ID is missing, ask the user for it. "
                "Once the tool returns a status, provide a final answer "
                "to the user."
    ),
    StructuredTool.from_function(
        func=process_returns,
        name="process_returns",
        description="Used to approve a return. Requires a valid Order ID and a Reason. If user" \
        "doesn't provide a reason, keep asking them for one until they give one. If user doesn't provide an order number, keep " \
        "asking for one until they provide it. Do not proceed with processing the return until the user has provided both a reason and a " \
        "order number. Do not invoke the tool until user has provided all needed arguments.",
        args_schema=ReturnInput, 
        handle_validation_error=(
            "A valid order ID and a return reason are required. "
            "Ask the user for any missing information. "
            "Do not invent a reason."
        )
    )
]

# Pulling prompt template from hub
prompt = hub.pull("hwchase17/structured-chat-agent")

# Initializing memory
memory = ConversationBufferMemory(
    memory_key="chat_history", return_messages=True)

# Initializing LLM
llm = ChatGoogleGenerativeAI(
    model = "gemini-3.1-flash-lite-preview",
    temperature=0
)

# Creating the ReAct agent using the create_react_agent function
agent = create_structured_chat_agent(
    llm=llm,
    tools=tools,
    prompt=prompt,
)

# Creating an agent executor from the agent and tools
agent_executor = AgentExecutor.from_agent_and_tools(
    agent=agent,
    tools=tools,
    verbose=True,
    memory=memory,
    handle_parsing_errors=True,
)

if __name__ == "__main__":
    while True:
        user_input = input("User: ")

        if user_input.lower() == "exit":
            break

        response = agent_executor.invoke({"input": user_input})
        print("Bot:", response["output"])