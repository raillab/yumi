"""Web teleop joystick for YuMi (both arms).

Run inside the container:
    python /work/teleop_joystick.py
then open http://localhost:5050/ in a browser on the host.

Per-arm controls:
    Mode 'linear'   -> X+/X-/Y+/Y-/Z+/Z- translate the TCP in world frame.
    Mode 'reorient' -> the same six buttons rotate the TCP around its own
                       (tool-frame) X/Y/Z axes.
    Step-size sliders adjust the per-click increment (mm or deg).
    Open / Close buttons drive the gripper.

All robot calls are serialized through a single lock so concurrent HTTP
requests don't race inside yumipy.
"""

from __future__ import print_function

import threading

from flask import Flask, jsonify, render_template_string, request

from yumipy import YuMiRobot
from yumipy.yumi_exceptions import YuMiControlException


app = Flask(__name__)
robot_lock = threading.Lock()
yumi = None


def fmt_yumi_error(exc):
    # YuMiControlException.__str__ leads with "Failed Request!" then dumps
    # the request/response on subsequent lines. The RAPID server's actual
    # message (e.g. "Unreachable Pose") lives in exc.res.message.
    res = getattr(exc, 'res', None)
    if res is not None:
        msg = getattr(res, 'message', '') or ''
        if msg:
            return msg
    return str(exc).replace('\n', ' | ')


PAGE = r"""
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>YuMi Teleop</title>
<style>
  body { font-family: sans-serif; margin: 20px; background: #f6f6f6; }
  h1 { margin: 0 0 16px; }
  .panels { display: flex; gap: 16px; flex-wrap: wrap; }
  .panel { background: white; padding: 16px; border-radius: 8px;
           box-shadow: 0 1px 4px rgba(0,0,0,0.1); width: 320px; }
  h2 { margin: 0 0 12px; }
  .row { margin: 8px 0; }
  .pad { display: grid; grid-template-columns: 60px 60px 60px;
         grid-template-rows: 50px 50px 50px;
         gap: 4px; justify-content: center; }
  .pad button, .zrow button {
    padding: 0; font-size: 14px; cursor: pointer;
    background: #4a90e2; color: white; border: none; border-radius: 4px;
  }
  .pad button:hover, .zrow button:hover { background: #357abd; }
  .pad button:active, .zrow button:active { background: #2a5d8f; }
  .pad .spacer { visibility: hidden; }
  .zrow { display: flex; gap: 6px; justify-content: center; margin-top: 6px; }
  .zrow button { flex: 1; padding: 10px; }
  .gripper { display: flex; gap: 6px; margin-top: 8px; }
  .gripper button { flex: 1; padding: 10px; font-size: 14px; cursor: pointer;
                    background: #e09040; color: white; border: none;
                    border-radius: 4px; }
  .gripper button:hover { background: #b87030; }
  .pose { font-family: monospace; font-size: 12px; background: #f0f0f0;
          padding: 8px; border-radius: 4px; white-space: pre; margin-top: 8px; }
  .status { font-family: monospace; font-size: 12px; color: #c33;
            min-height: 1em; margin-top: 4px; }
  label { font-size: 13px; }
  input[type=range] { width: 100%; }
  .mode-hint { font-style: italic; color: #666; font-size: 12px;
               margin-top: 4px; min-height: 1em; }
</style>
</head>
<body>
<h1>YuMi Teleop</h1>
<div class="panels">
  {% for arm in arms %}
  <div class="panel" data-arm="{{ arm }}">
    <h2>{{ arm|capitalize }} arm</h2>
    <div class="row">
      <label><input type="radio" name="mode-{{ arm }}" value="linear" checked> Linear</label>
      <label><input type="radio" name="mode-{{ arm }}" value="reorient"> Reorient</label>
    </div>
    <div class="mode-hint" data-role="mode-hint">Translate world X / Y / Z.</div>
    <div class="pad">
      <span class="spacer"></span>
      <button data-axis="y" data-sign="1">Y+</button>
      <span class="spacer"></span>
      <button data-axis="x" data-sign="-1">X-</button>
      <span class="spacer"></span>
      <button data-axis="x" data-sign="1">X+</button>
      <span class="spacer"></span>
      <button data-axis="y" data-sign="-1">Y-</button>
      <span class="spacer"></span>
    </div>
    <div class="zrow">
      <button data-axis="z" data-sign="-1">Z-</button>
      <button data-axis="z" data-sign="1">Z+</button>
    </div>
    <div class="row">
      <label>Linear step (mm): <span data-role="lin-step">10</span></label>
      <input type="range" min="1" max="50" value="10" data-role="lin-range">
    </div>
    <div class="row">
      <label>Rotation step (deg): <span data-role="rot-step">5</span></label>
      <input type="range" min="1" max="30" value="5" data-role="rot-range">
    </div>
    <div class="gripper">
      <button data-gripper="open">Open gripper</button>
      <button data-gripper="close">Close gripper</button>
    </div>
    <div class="pose" data-role="pose">...</div>
    <div class="status" data-role="status"></div>
  </div>
  {% endfor %}
</div>
<script>
function findRole(panel, role) { return panel.querySelector('[data-role="' + role + '"]'); }
function setStatus(panel, msg) { findRole(panel, 'status').textContent = msg || ''; }
function modeOf(arm) {
  return document.querySelector('input[name="mode-' + arm + '"]:checked').value;
}

async function post(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  });
  return res.json();
}

document.querySelectorAll('[data-arm]').forEach(function (panel) {
  var arm = panel.dataset.arm;
  var linRange = findRole(panel, 'lin-range');
  var rotRange = findRole(panel, 'rot-range');
  var linDisp = findRole(panel, 'lin-step');
  var rotDisp = findRole(panel, 'rot-step');
  var hint = findRole(panel, 'mode-hint');

  linRange.addEventListener('input', function () { linDisp.textContent = linRange.value; });
  rotRange.addEventListener('input', function () { rotDisp.textContent = rotRange.value; });

  panel.querySelectorAll('input[type=radio]').forEach(function (radio) {
    radio.addEventListener('change', function () {
      hint.textContent = modeOf(arm) === 'linear'
        ? 'Translate world X / Y / Z.'
        : 'Rotate around tool X / Y / Z.';
    });
  });

  panel.querySelectorAll('[data-axis]').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      setStatus(panel, '');
      var data = await post('/api/' + arm + '/move', {
        axis: btn.dataset.axis,
        sign: parseInt(btn.dataset.sign, 10),
        mode: modeOf(arm),
        lin_mm: parseInt(linRange.value, 10),
        rot_deg: parseInt(rotRange.value, 10)
      });
      if (data.error) setStatus(panel, 'ERR: ' + data.error);
    });
  });

  panel.querySelectorAll('[data-gripper]').forEach(function (btn) {
    btn.addEventListener('click', async function () {
      setStatus(panel, '');
      var data = await post('/api/' + arm + '/gripper', {
        action: btn.dataset.gripper
      });
      if (data.error) setStatus(panel, 'ERR: ' + data.error);
    });
  });

  async function poll() {
    try {
      var res = await fetch('/api/' + arm + '/pose');
      var data = await res.json();
      findRole(panel, 'pose').textContent =
        data.error ? ('ERR: ' + data.error) : data.pose;
    } catch (e) { /* transient; just retry */ }
    setTimeout(poll, 500);
  }
  poll();
});
</script>
</body>
</html>
"""


def get_arm(name):
    if name == 'left':
        return yumi.left
    if name == 'right':
        return yumi.right
    return None


def format_pose(pose):
    t = pose.translation
    r = pose.rotation
    lines = ["t (m): x={0:+.4f}  y={1:+.4f}  z={2:+.4f}".format(t[0], t[1], t[2])]
    for i in range(3):
        lines.append("R[{0}]:  {1:+.3f}  {2:+.3f}  {3:+.3f}".format(
            i, r[i][0], r[i][1], r[i][2]))
    return "\n".join(lines)


@app.route('/')
def index():
    return render_template_string(PAGE, arms=['left', 'right'])


@app.route('/api/<arm_name>/move', methods=['POST'])
def api_move(arm_name):
    arm = get_arm(arm_name)
    if arm is None:
        return jsonify(error="unknown arm: %s" % arm_name), 400
    body = request.get_json(force=True) or {}
    axis = body.get('axis')
    sign = int(body.get('sign', 0))
    mode = body.get('mode', 'linear')
    if axis not in ('x', 'y', 'z') or sign not in (-1, 1):
        return jsonify(error="bad axis/sign"), 400

    idx = {'x': 0, 'y': 1, 'z': 2}[axis]
    # Both modes go through goto_pose_delta. The RAPID server's CASE 1
    # (goto_pose with linear=True) hard-codes confdata to [-1,-1,0,3] in
    # the robtarget, so CalcJointT inside isPoseReachable rejects poses
    # whose IK doesn't fall on that branch - even small steps from the
    # current pose. goto_pose_delta uses Offs/RelTool(CRobT(), ...) which
    # inherits the arm's current confdata, so the pre-check succeeds.
    # Linear mode  -> Offs    (world-frame XYZ translation).
    # Reorient mode -> RelTool (tool-frame XYZ rotation, with zero trans).
    with robot_lock:
        try:
            if mode == 'linear':
                step_m = sign * int(body.get('lin_mm', 10)) / 1000.0
                trans = [0.0, 0.0, 0.0]
                trans[idx] = step_m
                arm.goto_pose_delta(tuple(trans))
            else:
                rot_deg = sign * int(body.get('rot_deg', 5))
                rot = [0.0, 0.0, 0.0]
                rot[idx] = rot_deg
                arm.goto_pose_delta((0.0, 0.0, 0.0), tuple(rot))
        except YuMiControlException as e:
            return jsonify(error=fmt_yumi_error(e))
    return jsonify(ok=True)


@app.route('/api/<arm_name>/gripper', methods=['POST'])
def api_gripper(arm_name):
    arm = get_arm(arm_name)
    if arm is None:
        return jsonify(error="unknown arm: %s" % arm_name), 400
    action = (request.get_json(force=True) or {}).get('action')
    if action not in ('open', 'close'):
        return jsonify(error="action must be 'open' or 'close'"), 400

    with robot_lock:
        try:
            if action == 'open':
                arm.open_gripper()
            else:
                arm.close_gripper()
        except YuMiControlException as e:
            return jsonify(error=fmt_yumi_error(e))
    return jsonify(ok=True)


@app.route('/api/<arm_name>/pose', methods=['GET'])
def api_pose(arm_name):
    arm = get_arm(arm_name)
    if arm is None:
        return jsonify(error="unknown arm: %s" % arm_name), 400
    with robot_lock:
        try:
            pose = arm.get_pose()
        except YuMiControlException as e:
            return jsonify(error=fmt_yumi_error(e))
    return jsonify(pose=format_pose(pose))


def main():
    global yumi
    yumi = YuMiRobot()
    try:
        print("Teleop UI: open http://localhost:5050/ in your browser.")
        # use_reloader=False keeps Flask from forking a child process that
        # would re-init YuMiRobot and fight for the controller sockets.
        app.run(host='0.0.0.0', port=5050, threaded=True, use_reloader=False)
    finally:
        yumi.stop()


if __name__ == '__main__':
    main()
