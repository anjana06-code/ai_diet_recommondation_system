import streamlit as st
import json
import base64
from datetime import datetime
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
import resend
import mysql.connector



st.set_page_config(page_title="AI-Based Diet Recommendation System", layout="wide")



if "result" not in st.session_state:
    st.session_state.result = None
if "pdf" not in st.session_state:
    st.session_state.pdf = None
if "email_status" not in st.session_state:
    st.session_state.email_status = ""



def calculate_bmi(weight, height_cm):
    h = height_cm / 100
    if h <= 0:
        return 0
    return round(weight / (h * h), 2)



def bmi_category(bmi):
    if bmi < 18.5:
        return "Underweight"
    elif bmi < 25:
        return "Normal"
    elif bmi < 30:
        return "Overweight"
    else:
        return "Obese"



def goal_key(goal):
    g = goal.lower()
    if "loss" in g:
        return "weight_loss"
    elif "gain" in g:
        return "weight_gain"
    return "maintenance"



def load_meals():
    with open("meals_data.json", "r") as f:
        return json.load(f)



def get_recommendation(food_pref, goal):
    data = load_meals()
    pref = "vegetarian" if food_pref == "Vegetarian" else "non_vegetarian"
    g = goal_key(goal)
    return data[pref][g]



def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Anj@062006",
        database="diet_db"
    )


def test_db_connection():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="Anj@062006",
            database="diet_db"
        )
        if conn.is_connected():
            st.success("Connected to MySQL")
        conn.close()
    except Exception as e:
        st.error(f"Connection failed: {e}")



def save_user_to_mysql(user, bmi, category):
    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        INSERT INTO users
        (name, email, age, gender, height, weight, food_pref, health, goal, bmi, category, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    values = (
        user["name"],
        user["email"],
        user["age"],
        user["gender"],
        user["height"],
        user["weight"],
        user["food_pref"],
        user["health"],
        user["goal"],
        bmi,
        category,
        datetime.now()
    )

    cursor.execute(query, values)
    conn.commit()
    cursor.close()
    conn.close()



def generate_pdf(user, bmi, category, meals, email):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []


    story.append(Paragraph("AI-Based Diet Recommendation System", styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Generated on: {datetime.now().strftime('%d-%m-%Y %H:%M')}", styles["Normal"]))
    story.append(Spacer(1, 12))


    table_data = [
        ["Name", user["name"]],
        ["Email", email],
        ["Age", str(user["age"])],
        ["Gender", user["gender"]],
        ["Height", f'{user["height"]} cm'],
        ["Weight", f'{user["weight"]} kg'],
        ["Food Preference", user["food_pref"]],
        ["Health Condition", user["health"]],
        ["Fitness Goal", user["goal"]],
        ["BMI", str(bmi)],
        ["BMI Category", category]
    ]


    table = Table(table_data, colWidths=[150, 330])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue),
        ("GRID", (0, 0), (-1, -1), 1, colors.grey),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke)
    ]))
    story.append(table)
    story.append(Spacer(1, 14))


    story.append(Paragraph("Meal Recommendation", styles["Heading2"]))
    story.append(Spacer(1, 8))


    for k in ["breakfast", "lunch", "snacks", "dinner", "avoid"]:
        story.append(Paragraph(f"<b>{k.title()}:</b> {', '.join(meals[k])}", styles["Normal"]))
        story.append(Spacer(1, 6))


    doc.build(story)
    buffer.seek(0)
    return buffer



def send_pdf_email(to_email, pdf_buffer, user_name):
    api_key = st.secrets["email"]["resend_api_key"]
    sender = st.secrets["email"]["sender"]
    resend.api_key = api_key


    pdf_b64 = base64.b64encode(pdf_buffer.getvalue()).decode("utf-8")


    email = resend.Emails.send({
        "from": sender,
        "to": [to_email],
        "subject": "Diet Recommendation Report",
        "html": f"<p>Hello {user_name},</p><p>Please find attached your diet recommendation report.</p>",
        "attachments": [
            {
                "filename": "Diet_Recommendation_Report.pdf",
                "content": pdf_b64
            }
        ]
    })
    return email



def main():
    st.title("AI-Based Diet Recommendation System")
    st.markdown("A simple mini project for personalized diet planning, PDF generation, and email-ready output.")

    test_db_connection()

    with st.form("diet_form"):
        c1, c2 = st.columns(2)


        with c1:
            name = st.text_input("Name")
            email = st.text_input("Email")
            age = st.number_input("Age", min_value=1, max_value=100, value=20)
            gender = st.selectbox("Gender", ["Male", "Female", "Other"])
            height = st.number_input("Height (cm)", min_value=50, max_value=250, value=160)


        with c2:
            weight = st.number_input("Weight (kg)", min_value=10.0, max_value=300.0, value=60.0)
            food_pref = st.selectbox("Food Preference", ["Vegetarian", "Non Vegetarian"])
            health = st.selectbox("Health Condition", ["Normal", "Diabetes", "Hypertension", "PCOS", "Other"])
            goal = st.selectbox("Fitness Goal", ["Weight Loss", "Weight Gain", "Maintenance"])


        submitted = st.form_submit_button("Generate Diet Plan")


    if submitted:
        if not name or not email:
            st.error("Please enter both Name and Email.")
            return


        bmi = calculate_bmi(weight, height)
        category = bmi_category(bmi)
        meals = get_recommendation(food_pref, goal)


        st.session_state.result = {
            "name": name,
            "email": email,
            "age": age,
            "gender": gender,
            "height": height,
            "weight": weight,
            "food_pref": food_pref,
            "health": health,
            "goal": goal,
            "bmi": bmi,
            "category": category,
            "meals": meals
        }

        try:
            save_user_to_mysql({
                "name": name,
                "email": email,
                "age": age,
                "gender": gender,
                "height": height,
                "weight": weight,
                "food_pref": food_pref,
                "health": health,
                "goal": goal
            }, bmi, category)
            st.success("User details saved to MySQL database.")
        except Exception as e:
            st.error(f"Database save failed: {e}")


        st.session_state.pdf = generate_pdf(
            st.session_state.result,
            bmi,
            category,
            meals,
            email
        )


        st.session_state.email_status = ""


    if st.session_state.result is not None:
        r = st.session_state.result


        st.subheader("Output Screen 1: User Input Summary")
        st.write({
            "Name": r["name"],
            "Email": r["email"],
            "Age": r["age"],
            "Gender": r["gender"],
            "Height": r["height"],
            "Weight": r["weight"],
            "Food Preference": r["food_pref"],
            "Health Condition": r["health"],
            "Fitness Goal": r["goal"]
        })


        st.subheader("Output Screen 2: Diet Recommendation")
        st.write(f"**BMI:** {r['bmi']}")
        st.write(f"**BMI Category:** {r['category']}")
        st.write(f"**Breakfast:** {', '.join(r['meals']['breakfast'])}")
        st.write(f"**Lunch:** {', '.join(r['meals']['lunch'])}")
        st.write(f"**Snacks:** {', '.join(r['meals']['snacks'])}")
        st.write(f"**Dinner:** {', '.join(r['meals']['dinner'])}")
        st.write(f"**Foods to Avoid:** {', '.join(r['meals']['avoid'])}")


        st.subheader("Output Screen 3: PDF Generation")
        st.success("PDF report generated successfully.")
        st.download_button(
            "Download PDF Report",
            data=st.session_state.pdf.getvalue(),
            file_name="Diet_Recommendation_Report.pdf",
            mime="application/pdf"
        )


        st.subheader("Output Screen 4: Email Confirmation")


        def handle_send_email():
            try:
                send_pdf_email(r["email"], st.session_state.pdf, r["name"])
                st.session_state.email_status = f"Report sent successfully to {r['email']}"
            except Exception as e:
                st.session_state.email_status = f"Email sending failed: {e}"


        st.button("Send Report to Email", on_click=handle_send_email)


        if st.session_state.email_status:
            if "successfully" in st.session_state.email_status:
                st.success(st.session_state.email_status)
            else:
                st.error(st.session_state.email_status)
    else:
        st.info("Generate the diet plan first.")



if __name__ == "__main__":
    main()