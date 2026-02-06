# To install: pip install tavily-python
from requests import get
from tavily import TavilyClient


class Search_item:
    def __init__(
        self,
        title=None,
        url=None,
        content=None,
        image=None,
        raw_content=None,
        score=None,
        domain=None,
        date=None,
    ):
        self.title = title
        self.url = url
        self.content = content
        self.raw_content = raw_content
        self.image = image
        self.score = score
        self.domain = domain
        self.date = date

    # 可选：添加 __repr__ 方法以便更好地显示对象信息
    def __repr__(self):
        return f"Search_item(title='{self.title}', url='{self.url}')"


client = TavilyClient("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")
# 添加 include_raw_content=True 参数以获取更多内容
response = client.search(query="dji在X (Twitter)上的评论")
# print("Full response:")
# print(response)

results = [
    Search_item(
        title=item.get("title"),
        url=item.get("url"),
        content=item.get("content"),  # 这个字段可能为空
        raw_content=item.get("raw_content"),  # 使用 raw_content 获取详细内容
        image=item.get("image"),
        score=item.get("score"),
        domain=item.get("domain"),
        date=item.get("date"),
    )
    for item in response.get("results", [])
]

# print("\nResults:")
for result in results:
    print(f"Title: {result.title}")
    print(f"URL: {result.url}")
    print(f"Content preview: {result.content[:100] if result.content else 'None'}")
    print(
        f"Raw content preview: {result.raw_content[:100] if result.raw_content else 'None'}"
    )
    print("-" * 50)
