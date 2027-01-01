"""REST API and browser demo for Lecture 11."""
from collections import deque
from datetime import datetime, timedelta, timezone
from hmac import compare_digest
from pathlib import Path
from secrets import token_bytes
from threading import RLock

from flask import Flask, g, jsonify, render_template, request, send_file, url_for
import jwt

ISSUER = 'int1405-lab11'
AUDIENCE = 'orders-api'
DEMO_ACCOUNTS = {
    'lab-demo': ('orders-demo', 'editor'),
    'lab-viewer': ('orders-viewer', 'viewer'),
}
TRANSITIONS = {
    'PENDING': {'pay': 'PAID', 'cancel': 'CANCELLED'},
    'PAID': {'ship': 'SHIPPED'},
    'SHIPPED': {},
    'CANCELLED': {},
}
EDITABLE = {'PENDING'}
DELETABLE = {'PENDING', 'CANCELLED'}


def create_app():
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024
    lock = RLock()
    signing_key = token_bytes(32)
    orders = {}
    trace = deque(maxlen=100)
    next_id = 1

    def problem(status, message):
        response = jsonify(error=message)
        if status == 401:
            response.headers['WWW-Authenticate'] = 'Bearer realm="orders-api"'
        return response, status

    def order_fields():
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or set(body) != {'item', 'quantity'}:
            return None
        item, quantity = body['item'], body['quantity']
        if not isinstance(item, str) or not 1 <= len(item.strip()) <= 100:
            return None
        if type(quantity) is not int or not 1 <= quantity <= 1000:
            return None
        return dict(item=item.strip(), quantity=quantity)

    def link(endpoint, method, **params):
        return dict(href=url_for(endpoint, **params), method=method)

    def view(order):
        order_id = order['id']
        links = {
            'self': link('order_resource', 'GET', order_id=order_id),
            'collection': link('order_collection', 'GET'),
        }
        if g.role == 'editor':
            if order['state'] in EDITABLE:
                links['update'] = link('order_resource', 'PUT', order_id=order_id)
            if order['state'] in DELETABLE:
                links['delete'] = link('order_resource', 'DELETE', order_id=order_id)
            for action in TRANSITIONS[order['state']]:
                links[action] = link('order_transition', 'POST', order_id=order_id, action=action)
        return dict(order, _links=links)

    @app.before_request
    def authenticate():
        if not request.path.startswith('/api/v1/'):
            return None
        parts = request.headers.get('Authorization', '').split()
        if len(parts) != 2 or parts[0].lower() != 'bearer':
            return problem(401, 'Cần Bearer token.')
        try:
            claims = jwt.decode(parts[1], signing_key, algorithms=['HS256'],
                                issuer=ISSUER, audience=AUDIENCE,
                                options={'require': ['exp', 'iat', 'sub', 'iss', 'aud']})
            credentials = DEMO_ACCOUNTS.get(claims['sub'])
        except (jwt.InvalidTokenError, TypeError):
            credentials = None
        if credentials is None:
            return problem(401, 'Bearer token hết hạn hoặc không hợp lệ.')
        g.role = credentials[1]
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and g.role != 'editor':
            return problem(403, 'Tài khoản chỉ có quyền đọc.')
        return None

    @app.after_request
    def record_http(response):
        if request.path.startswith('/api/v1/') or request.path == '/demo/token':
            response.headers['Cache-Control'] = 'no-store'
            row = dict(method=request.method, path=request.path, status=response.status_code)
            with lock:
                trace.append(row)
            print(f"[HTTP {row['method']} {row['path']}] -> {response.status}", flush=True)
        return response

    @app.errorhandler(404)
    def missing(_):
        return problem(404, 'Không tìm thấy tài nguyên.')

    @app.errorhandler(405)
    def bad_method(error):
        response = error.get_response()
        response.data = app.json.dumps({'error': 'Phương thức không được hỗ trợ.'})
        response.content_type = 'application/json'
        return response

    @app.get('/')
    def index():
        return render_template('index.html')

    @app.get('/openapi.yaml')
    def openapi():
        return send_file(Path(__file__).with_name('openapi.yaml'), mimetype='application/yaml')

    @app.get('/demo/trace')
    def trace_view():
        with lock:
            return jsonify(events=list(trace))

    @app.post('/demo/token')
    def token():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return problem(400, 'Cần thông tin đăng nhập dạng JSON.')
        username, password = body.get('username'), body.get('password')
        if not isinstance(username, str) or not isinstance(password, str):
            return problem(400, 'Cần username và password.')
        credentials = DEMO_ACCOUNTS.get(username)
        if credentials is None or not compare_digest(password.encode(), credentials[0].encode()):
            return problem(401, 'Tài khoản demo hoặc mật khẩu sai.')
        now = datetime.now(timezone.utc)
        jwt_token = jwt.encode(dict(sub=username, iss=ISSUER, aud=AUDIENCE, iat=now,
                                    exp=now + timedelta(minutes=15)), signing_key, algorithm='HS256')
        return jsonify(access_token=jwt_token, token_type='Bearer', expires_in=900)

    @app.route('/api/v1/orders', methods=['GET', 'POST'])
    def order_collection():
        nonlocal next_id
        with lock:
            if request.method in {'GET', 'HEAD'}:
                links = {'self': link('order_collection', 'GET')}
                if g.role == 'editor':
                    links['create'] = link('order_collection', 'POST')
                return jsonify(orders=[view(order) for order in orders.values()], _links=links)
            fields = order_fields()
            if fields is None:
                return problem(400, 'Cần item 1–100 ký tự và quantity nguyên từ 1 đến 1000.')
            order_id = next_id
            next_id += 1
            order = orders[order_id] = dict(id=order_id, state='PENDING', **fields)
            return jsonify(view(order)), 201, {'Location': url_for('order_resource', order_id=order_id)}

    @app.route('/api/v1/orders/<int:order_id>', methods=['GET', 'PUT', 'DELETE'])
    def order_resource(order_id):
        with lock:
            order = orders.get(order_id)
            if order is None:
                return problem(404, 'Không tìm thấy đơn hàng.')
            if request.method in {'GET', 'HEAD'}:
                return jsonify(view(order))
            if request.method == 'DELETE':
                if order['state'] not in DELETABLE:
                    return problem(409, 'Chỉ xóa được đơn đang chờ hoặc đã hủy.')
                del orders[order_id]
                return '', 204
            if order['state'] not in EDITABLE:
                return problem(409, 'Chỉ sửa được đơn đang chờ.')
            fields = order_fields()
            if fields is None:
                return problem(400, 'Cần item 1–100 ký tự và quantity nguyên từ 1 đến 1000.')
            order.update(fields)
            return jsonify(view(order))

    @app.post('/api/v1/orders/<int:order_id>/<any(pay,cancel,ship):action>')
    def order_transition(order_id, action):
        with lock:
            order = orders.get(order_id)
            if order is None:
                return problem(404, 'Không tìm thấy đơn hàng.')
            target = TRANSITIONS[order['state']].get(action)
            if target is None:
                return problem(409, f'Không thể {action} khi đơn ở trạng thái {order["state"]}.')
            order['state'] = target
            return jsonify(view(order))

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=5111, threaded=True)
