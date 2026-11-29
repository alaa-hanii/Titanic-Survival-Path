# algorithms/bfs.py
# BFS: بتفتح الخلايا القريبة الأول، دايرة بعد دايرة زي موجة في الميّه
# عشان كده أول ما توصل للميناء تكون وصلت بأقل عدد خطوات

from collections import deque          # deque = طابور سريع جاهز في بايثون
from ship_env import SearchResult      # الشكل اللي الواجهة مستنياه كنتيجة


def bfs(env):
    # env = العالم كله: الخريطة والجيران والبداية والهدف
    start, goal = env.start, env.goal  # مكان السفينة ومكان الميناء

    explored = []          # دفتر الزيارات: كل خلية زرناها بالترتيب (الواجهة بتلوّنها منه)
    nodes_expanded = 0     # عدّاد: كام خلية فتحناها وجبنا جيرانها
    parent = {start: None} # دفتر "جيت منين؟": السفينة ملهاش أب (None)
                           # وكمان بيقولنا "الخلية دي اتشافت قبل كده؟"
    queue = deque([start]) # الطابور: بنبدأ بالسفينة لوحدها

    # كرّر طول ما فيه خلايا مستنية في الطابور
    while queue:
        current = queue.popleft()      # اسحب أول واحد في الطابور (الأقدم)
        explored.append(current)       # سجّل إننا زرناه

        # وصلنا الميناء؟ يبقى خلاص، نبني الطريق
        if current == goal:
            path = []
            node = goal
            while node is not None:        # امشي لورا من الميناء للسفينة
                path.append(node)          # اكتب الخلية
                node = parent[node]        # وانتقل للخلية اللي جيت منها
            path.reverse()                 # الطريق طلع مقلوب، اقلبيه فيبقى من السفينة للميناء
            return SearchResult(path=path, explored=explored, expanded=nodes_expanded)

        # مش الميناء؟ نفتح الخلية ونشوف جيرانها
        nodes_expanded += 1
        for nxt in env.neighbors(current):   # الجيران المسموحين بس (من غير جبال)
            if nxt not in parent:            # أول مرة نشوف الجار ده؟
                parent[nxt] = current        # سجّل إننا جيناله من الخلية الحالية
                queue.append(nxt)            # حطه في آخر الطابور (هييجي دوره بعدين)

    # الطابور خلص ومالقيناش الميناء = مفيش طريق
    return SearchResult(path=None, explored=explored, expanded=nodes_expanded)