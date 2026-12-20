package selfsts.bridge;
import com.google.gson.JsonParser;
import java.util.Collections;
public class CheckDeckHint {
 public static void main(String[] args) {
  assert Advisor.accept(new JsonParser().parse("{seq:1,deck:{title:'牌组'}}"));
  DeckPanel.Style st=Advisor.deck();
  DeckPanel.Cell c=DeckPanel.cells(Collections.emptyList(),23,st,String::length).get(0);
  assert c.tail.equals(" 23   C 隐藏");
  assert c.w==c.text.length()+c.tail.length();
  System.out.println("deck hint OK");
 }
}
