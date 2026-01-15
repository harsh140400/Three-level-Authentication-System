import pyotp
import base64

def generate_otp_secret():
    return pyotp.random_base32()
