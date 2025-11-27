---
id: yumi-calibration
title: Calibrating the YuMi Robot
sidebar_label: Calibration
description: Step-by-step procedure to update revolution counters and calibrate the ABB IRB 14000 YuMi robot at the RAIL Lab.
---

# 🤖 YuMi Calibration Instructions

YuMi (ABB IRB 14000) uses **incremental encoders**, meaning it loses its joint reference if battery backup power is lost, or if the robot is moved with motors off.  
When this happens, the robot must be **manually calibrated** by updating the *revolution counters*.

This page documents the **official calibration workflow used in the RAIL Lab**.

---

## ⚠️ When Calibration Is Required

You must perform calibration if you see any of the following:

- **Event 38200 — Battery backup lost (SMB)**  
- **Revolution counters not updated**
- **Joint out of calibration**
- After **replacing the SMB battery**
- After moving the robot **while powered off**
- After **transporting** the robot
- After major mechanical adjustments

---

## 🛡 Safety Checklist

Before calibrating:

- Ensure the workspace is clear of people and obstacles.
- Switch the robot to **Manual mode**.
- Ensure motors are **Off** before manually moving joints.
- Make sure the **emergency stop** is accessible.
- Never force a joint if it resists movement.

---

## 🧭 Calibration Pose (Marker Alignment)

YuMi must be placed in its **mechanical alignment pose** by matching the white joint markers on each joint.

### Recommended reference angles (approximate):

**Left Arm**
```
[0, -130, 30, 0, 40, 0, 135]
```

**Right Arm**
```
[0, -130, 30, 0, 40, 0, -135]
```

These values correspond closely to the physical marker alignment but the **markers themselves are the true reference**.

Tips:
- Move slowly and support the arm.
- Never push a joint against hard resistance.
- Use low-speed jogging in Manual mode for fine adjustments.

---

# 🛠 Step-by-Step Calibration

## **1️⃣ Enter Manual Mode**
1. On the teach pendant, press the **bottom-right mode button**.
2. Select **Manual**.
3. Turn motors **Off**.

---

## **2️⃣ Move Arms Into Calibration Pose**
1. Manually align each joint’s physical calibration markers.
2. Use the reference angles above only as a guide.
3. Ensure both left and right arms are aligned.

---

## **3️⃣ Open the Calibration Menu**
1. Tap the **top-left menu icon** on the pendant.
2. Go to **Calibration**.
3. Select **Update Revolution Counters**.

---

## **4️⃣ Update Revolution Counters**
For each arm:

1. Select **Left Arm** or **Right Arm**.
2. Press **Play (▶)** to begin the update.
3. Press **OK** on all prompts.
4. Wait for the update to complete.
5. Repeat for the other arm.

---

## **5️⃣ Clear Warnings & Re-Enable Motors**
- Check that calibration warnings have disappeared.
- Turn **Motors On**.
- If warnings persist, recheck marker alignment and repeat calibration.

---

## **6️⃣ Verify Motion (Manual Mode)**
- Jog each joint slightly to verify smooth motion.
- Run a simple known-safe pose or short script.
- Make sure there are no sudden jumps or offsets.

---

## **7️⃣ Switch to Auto Mode (Optional)**
When calibration is verified:

1. Switch to **Auto** mode.
2. Ensure workspace is clear.
3. Run the program slowly at first.
4. Monitor the first run carefully.

---

# 🔍 Post-Calibration Checks

After completing the process:

- Power-cycle the controller and confirm no calibration warnings reappear.
- Log the calibration in the **RAIL Lab maintenance log**.
- If errors reoccur (especially **38200**), inspect:
  - SMB battery
  - SMB wiring harness
  - Axis computer connections

---

# 🧩 Troubleshooting

### **Calibration fails on a joint**
- Marker misalignment  
- Mechanical blockage  
- Repeat the calibration step for that arm

---

### **Error 38200 keeps coming back**
- SMB battery is dead  
- SMB wiring is loose  
- Replace SMB battery and redo calibration

---

### **Robot motion looks offset**
- Recheck joints 2 & 3 markers (largest kinematic influence)
- Compare with a reference pose
- If error persists, notify RAIL Lab robotics lead

---

## 📘 Additional Notes

- Full calibration details are available in the **YuMi Product Manual** (ABB Library).  
- It is recommended to perform a quick calibration check after:
  - Power failures  
  - Hardware work on the robot  
  - Battery replacement  

_Last updated: November 2025 — RAIL Lab Robotics Team_
