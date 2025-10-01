import tkinter as tk
import RPi.GPIO as GPIO  # Import the GPIO library
import math
import threading
import time

# GPIO pin for Tachometer Hall Effect sensor for RPM
HALL_SENSOR_PIN = 5
# GPIO pin for Speedometer Hall Effect sensor for Speed
HALL2_SENSOR_PIN = 6
# Pulses per revolution of the wheel or shaft (set according to your hardware)
PULSES_PER_REV = 1
# Circumference of the wheel in inches for speed calculation
WHEEL_CIRCUMFERENCE_IN = 78.5  # Adjust this to your specific wheel size

GPIO.setmode(GPIO.BCM)  # Use BCM pin numbering

# Setup GPIO for tachometer
GPIO.setup(HALL_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
# Setup GPIO for Speedometer
GPIO.setup(HALL2_SENSOR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)
# Define GPIO pins for gear states
GEAR_PINS = {
    "R": 17,
    "L": 23,
    "H": 22
}

# Set up GPIO for gears
for pin in GEAR_PINS.values():
    GPIO.setup(pin, GPIO.IN)  # No pull-up resistor


class GearDisplayApp:
    def __init__(self, master):
        self.master = master
        self.frame = tk.Frame(master, bg="#353535")
        self.frame.pack(side="left", padx=100, pady=30)

        # Static label part ("Current Gear:")
        self.label_static = tk.Label(
            self.frame, text="Current Gear:",
            font=("Helvetica", 12, "bold"),
            fg="#FFFFFF", bg="#353535"
        )
        self.label_static.grid(row=0, column=0)

        # Gear part label (to display gear with a different color)
        self.label_gear = tk.Label(
            self.frame, text="Reading Gear...",
            font=("Helvetica", 100, "bold"),
            fg="#5CFF47", bg="#353535"
        )
        self.label_gear.grid(row=1, column=0)

        self.update_gear()

    def read_gear(self):
        # Read GPIO pins to determine gear state
        for gear, pin in GEAR_PINS.items():
            if GPIO.input(pin) == GPIO.LOW:  # Check if the pin is LOW
                return gear
        return "N"  # Neutral if no gear is engaged

    def update_gear(self):
        gear = self.read_gear()
        # Update the gear label with a new color
        if gear == "N":
            color = "#00FF00"  # Green for Neutral
        elif gear == "L":
            color = "#FFEE00"  # Yellow for Low
        elif gear == "R":
            color = "#FF8800"  # Orange for Reverse
        elif gear == "H":
            color = "#FF0000"  # Red for High
        else:
            color = "#FFFFFF"  # Default to white if unknown

        # Update the gear part dynamically with new color
        self.label_gear.config(text=gear, fg=color)

        # Re-run the update every 500ms
        self.master.after(500, self.update_gear)


class Tachometer:
    def __init__(self, master, max_rpm=3600):
        self.master = master
        self.master.title("Semi-Circle Tachometer")
        self.frame = tk.Frame(master, bg="#FFFFFF")
        self.frame.pack(side="right", padx=10, pady=0)

        self.max_rpm = max_rpm
        self.canvas = tk.Canvas(self.frame, width=400, height=200, bg="#FFFFFF")
        self.canvas.pack(side="top")

        self.label_rpm = tk.Label(
            self.frame, text="Reading RPM...",
            font=("Helvetica", 24, "bold"),
            fg="#000000", bg="#FFFFFF"
        )
        self.label_rpm.pack(side="bottom")

        self.label_staticrpm = tk.Label(
            self.frame, text="Engine RPM's (x100)",
            font=("Helvetica", 24, "bold"),
            fg="#000000", bg="#FFFFFF"
        )
        self.label_staticrpm.pack(side="top")

        self.draw_semi_circle()
        self.needle = self.canvas.create_line(200, 200, 200, 100, fill='red', width=2)

        # Initialize attributes BEFORE starting animation and callbacks
        self.angle = 0
        self.pulse_count = 0
        self.rpm = 0
        self.lock = threading.Lock()

        # Setup GPIO event detection for hall sensor pulses
        GPIO.add_event_detect(HALL_SENSOR_PIN, GPIO.FALLING, callback=self.pulse_callback, bouncetime=5)

        # Start RPM calculation timer
        self.master.after(1000, self.calculate_rpm)

        # Start needle animation
        self.animate_needle()
        self.update_RPM()

    def draw_semi_circle(self):
        # Draw the semi-circle
        self.canvas.create_arc(50, 50, 350, 350, start=0, extent=180, outline='black', width=2)

        # Draw RPM labels
        for i in range(0, self.max_rpm, 200):
            angle = math.radians(180 * (i / self.max_rpm))
            x = 200 + 150 * math.cos(angle)
            y = 200 - 150 * math.sin(angle)
            i = round(abs(i - 3600) / 100)
            if 0 <= i < 18:
                self.canvas.create_text(x - 15, y - 10, text=str(i), fill='black', font=("Arial", 9))
                self.canvas.create_line(x, y, x + 5, y + 5, fill='black', width=2)
            elif i == 18:
                self.canvas.create_text(x, y - 15, text=str(i), fill='black', font=("Arial", 10))
                self.canvas.create_line(x, y, x, y + 5, fill='black', width=2)
            else:
                self.canvas.create_text(x + 15, y - 10, text=str(i), fill='black', font=("Arial", 9))
                self.canvas.create_line(x, y, x - 5, y + 5, fill='black', width=2)

    def pulse_callback(self, channel):
        # Increment pulse count safely in callback
        with self.lock:
            self.pulse_count += 1

    def calculate_rpm(self):
        # Calculate RPM from pulses counted in the last second
        with self.lock:
            pulses = self.pulse_count
            self.pulse_count = 0

        # RPM calculation: (pulses per second) / pulses per revolution * 60 seconds
        self.rpm = (pulses / PULSES_PER_REV) * 60

        # Clamp RPM to max_rpm
        if self.rpm > self.max_rpm:
            self.rpm = self.max_rpm

        # Schedule next calculation in 1 second
        self.master.after(500, self.calculate_rpm)

    def animate_needle(self):
        # Animate needle to current RPM position smoothly
        # Get current angle target
        target_angle = 180 * (self.rpm / self.max_rpm)

        # Simple easing for needle movement
        easing = 0.1
        self.angle += (target_angle - self.angle) * easing

        self.update_needle()
        self.master.after(50, self.animate_needle)

    def update_needle(self):
        angle_rad = math.radians(180 - self.angle)
        x = 200 + 150 * math.cos(angle_rad)
        y = 200 - 150 * math.sin(angle_rad)
        self.canvas.coords(self.needle, 200, 200, x, y)

    def update_RPM(self):
        self.label_rpm.config(text=f"{int(self.rpm)}", fg="#000000")
        self.master.after(100, self.update_RPM)


class Speedometer:
    def __init__(self, master, max_speed=140):
        self.master = master
        self.frame = tk.Frame(master, bg="#FFFFFF")
        self.frame.pack(side="right", padx=10, pady=30)
        self.max_speed = max_speed
        self.pulse_count = 0
        self.speed = 0
        self.lock = threading.Lock()

        # Gauge
        self.canvas = tk.Canvas(self.frame, width=400, height=200, bg="#FFFFFF")
        self.canvas.pack(side="top")

        # Speed part label
        self.label_speed = tk.Label(
            self.frame, text="Reading speed...",
            font=("Helvetica", 24, "bold"),
            fg="#000000", bg="#FFFFFF"
        )
        self.label_speed.pack(side="bottom")

        self.label_staticspeed = tk.Label(
            self.frame, text="Speed (MPH)",
            font=("Helvetica", 24, "bold"),
            fg="#000000", bg="#FFFFFF"
        )
        self.label_staticspeed.pack(side="bottom")
        self.draw_semi_circle()
        self.needle = self.canvas.create_line(200, 200, 200, 100, fill='blue', width=2)
        self.angle = 0

        # Setup GPIO event detection
        GPIO.add_event_detect(HALL2_SENSOR_PIN, GPIO.FALLING, callback=self.pulse_callback, bouncetime=5)

        # Start speed calculation timer
        self.master.after(1000, self.calculate_speed)

        # Start needle animation
        self.animate_needle()
        self.update_speed_label()

    def draw_semi_circle(self):
        self.canvas.create_arc(50, 50, 350, 350, start=0, extent=180, outline='black', width=2)

        for i in range(0, self.max_speed + 1, 10):
            angle = math.radians(180 * (i / self.max_speed))
            x = 200 + 150 * math.cos(angle)
            y = 200 - 150 * math.sin(angle)
            self.canvas.create_text(x, y - 10, text=str(i), fill='black', font=("Arial", 9))

    def pulse_callback(self, channel):
        with self.lock:
            self.pulse_count += 1

    def calculate_speed(self):
        with self.lock:
            pulses = self.pulse_count
            self.pulse_count = 0

        # Speed calculation: (pulses per second) * wheel circumference * 60 minutes / 63360 (inches per mile)
        speed_in_mph = (pulses / PULSES_PER_REV) * WHEEL_CIRCUMFERENCE_IN * 60 * 60 / 63360
        self.speed = speed_in_mph

        # Clamp speed to max_speed
        if self.speed > self.max_speed:
            self.speed = self.max_speed

        self.master.after(500, self.calculate_speed)

    def animate_needle(self):
        target_angle = 180 * (self.speed / self.max_speed)
        easing = 0.1
        self.angle += (target_angle - self.angle) * easing

        self.update_needle()
        self.master.after(50, self.animate_needle)

    def update_needle(self):
        angle_rad = math.radians(180 - self.angle)
        x = 200 + 150 * math.cos(angle_rad)
        y = 200 - 150 * math.sin(angle_rad)
        self.canvas.coords(self.needle, 200, 200, x, y)

    def update_speed_label(self):
        self.label_speed.config(text=f"{int(self.speed)}", fg="#000000")
        self.master.after(100, self.update_speed_label)


# Main window and application setup
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Vehicle Dashboard")
    root.geometry("1000x500")
    root.configure(bg="#353535")

    app_gear = GearDisplayApp(root)
    app_tach = Tachometer(root)
    app_speed = Speedometer(root)

    root.mainloop()

    # Clean up GPIO settings when the application is closed
    GPIO.cleanup()