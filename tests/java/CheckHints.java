package selfsts.bridge;
import com.google.gson.JsonParser;
public class CheckHints {
  static void send(boolean lost){
    assert Advisor.accept(new JsonParser().parse("{seq:1, lost:"+lost+",lines:[[['test','dim']]]}"));
  }
  public static void main(String[] args){
    Advisor.autoplay=false;
    send(false);
    assert Advisor.panel().size()==2;
    Advisor.toggleHints();
    assert !Advisor.autoplay && Advisor.hintsHidden() && Advisor.panel().size()==1;
    assert Advisor.panel().get(0).texts.toString().contains("   F:");
    Advisor.autoplay=true;
    Advisor.toggleHints();
    assert Advisor.autoplay && !Advisor.hintsHidden();
    Advisor.autoplay=false;
    assert Advisor.hintsHidden();
    send(true);
    assert Advisor.panel().get(0).texts.contains("test");
    send(false);
    assert Advisor.panel().size()==1;
    Advisor.toggleHints();
    assert !Advisor.autoplay && Advisor.panel().size()==2;
    System.out.println("Hints OK");
  }
}
